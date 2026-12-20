#!/usr/bin/env python3
"""
Pull the structured parts out of one HTML page: metadata, JSON-LD, tables, headings and links.

  python scripts/page_extract.py <url | file | -> [--base URL] [--only meta,jsonld,tables,headings,links]
                                 [--type Product] [--agent NAME] [--authorized] [--out FILE]

Run this before writing selectors: many pages already carry clean JSON-LD or plain tables.
A URL is fetched once, after a robots.txt check. --authorized skips that check when you own the site
or have written permission. JavaScript is not executed.
Exit code: 0 ok, 2 input or network error, 3 disallowed. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import robots_check
from record_io import use_utf8, write_text

PARTS = ("meta", "jsonld", "tables", "headings", "links")
MAX_BYTES = 10 * 1024 * 1024
SKIP_TEXT = {"script", "style", "noscript", "template", "svg"}


def squash(text: str) -> str:
    return " ".join(re.sub("[\u200b\u200c\u200d\ufeff]", "", text).split())


class PageParser(HTMLParser):
    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.meta: dict[str, object] = {}
        self.jsonld_raw: list[str] = []
        self.tables: list[dict] = []
        self.headings: list[dict] = []
        self.links: list[dict] = []
        self._ld: list[str] | None = None
        self._title: list[str] | None = None
        self._heading: tuple[int, list[str]] | None = None
        self._link: tuple[str, list[str]] | None = None
        self._stack: list[dict] = []  # open tables, innermost last
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "script" and a.get("type", "").split(";")[0].strip().lower() == "application/ld+json":
            self._ld = []
            return
        if tag in SKIP_TEXT:
            self._skip += 1
            return
        if tag == "html" and a.get("lang"):
            self.meta["lang"] = a["lang"]
        elif tag == "base" and a.get("href"):
            self.base = urljoin(self.base, a["href"])
        elif tag == "title" and "title" not in self.meta:
            self._title = []
        elif tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key in ("description", "author", "robots", "keywords") or key.startswith(
                    ("og:", "twitter:", "article:", "product:")):
                self.meta.setdefault(key, squash(a.get("content", "")))
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.meta["canonical"] = urljoin(self.base, a.get("href", ""))
        elif re.fullmatch("h[1-6]", tag):
            self._heading = (int(tag[1]), [])
        elif tag == "a" and a.get("href"):
            self._close_link()
            self._link = (a["href"], [])
        elif tag == "table":
            self._stack.append({"caption": a.get("aria-label") or None, "rows": [], "cell": None, "in_caption": None})
        elif self._stack:
            table = self._stack[-1]
            if tag == "caption":
                table["in_caption"] = []
            elif tag == "tr":
                self._close_cell(table)
                table["rows"].append([])
            elif tag in ("td", "th"):
                self._close_cell(table)
                if not table["rows"]:
                    table["rows"].append([])
                span = a.get("colspan", "1")
                table["cell"] = {"text": [], "header": tag == "th",
                                 "span": min(int(span), 100) if span.isdecimal() and int(span) > 0 else 1}
            elif tag in ("br", "p", "div", "li"):
                self.handle_data(" ")

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            self.jsonld_raw.append("".join(self._ld))
            self._ld = None
        elif tag in SKIP_TEXT:
            self._skip = max(0, self._skip - 1)
        elif tag == "title" and self._title is not None:
            self.meta["title"] = squash("".join(self._title))
            self._title = None
        elif re.fullmatch("h[1-6]", tag) and self._heading:
            text = squash("".join(self._heading[1]))
            if text:
                self.headings.append({"level": self._heading[0], "text": text})
            self._heading = None
        elif tag == "a":
            self._close_link()
        elif self._stack:
            table = self._stack[-1]
            if tag in ("td", "th", "tr"):
                self._close_cell(table)
            elif tag == "caption" and table["in_caption"] is not None:
                table["caption"] = squash("".join(table["in_caption"])) or table["caption"]
                table["in_caption"] = None
            elif tag == "table":
                self._close_cell(table)
                self._finish_table(self._stack.pop())

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
            return
        if self._skip:
            return
        if self._title is not None:
            self._title.append(data)
        if self._heading:
            self._heading[1].append(data)
        if self._link:
            self._link[1].append(data)
        if self._stack:
            table = self._stack[-1]
            if table["in_caption"] is not None:
                table["in_caption"].append(data)
            elif table["cell"]:
                table["cell"]["text"].append(data)

    def close(self):
        super().close()
        self._close_link()
        while self._stack:
            self._close_cell(self._stack[-1])
            self._finish_table(self._stack.pop())

    def _close_link(self):
        if self._link:
            href, text = self._link
            if not re.match(r"(?i)\s*(javascript:|data:|#)", href):
                self.links.append({"text": squash("".join(text)), "url": urljoin(self.base, href.strip())})
            self._link = None

    @staticmethod
    def _close_cell(table):
        cell = table["cell"]
        if cell:
            table["rows"][-1].extend([(squash("".join(cell["text"])), cell["header"])] * cell["span"])
            table["cell"] = None

    def _finish_table(self, table):
        rows = [r for r in table["rows"] if r]
        if not rows:
            return
        has_header = all(header for _, header in rows[0])
        headers = [text for text, _ in rows[0]] if has_header else []
        body = [[text for text, _ in r] for r in (rows[1:] if has_header else rows)]
        self.tables.append({"caption": table["caption"], "headers": headers, "rows": body, "row_count": len(body)})


def _types(item: dict) -> list:
    kind = item.get("@type")
    return kind if isinstance(kind, list) else [kind]


def parse_jsonld(blocks: list[str], wanted: str | None) -> tuple[list[dict], int]:
    items: list[dict] = []
    broken = 0
    for block in blocks:
        try:
            data = json.loads(block.strip(), strict=False)
        except ValueError:
            broken += 1
            continue
        for entry in data if isinstance(data, list) else [data]:
            if not isinstance(entry, dict):
                continue
            graph = entry.get("@graph")
            if isinstance(graph, list):
                items.extend(g for g in graph if isinstance(g, dict))
            else:
                items.append(entry)
    return [i for i in items if not wanted or wanted in _types(i)], broken


def extract(html: str, base: str = "", only: tuple[str, ...] = PARTS, wanted: str | None = None) -> dict:
    parser = PageParser(base)
    parser.feed(html)
    parser.close()
    result: dict[str, object] = {"source": base or None}
    if "meta" in only:
        result["meta"] = parser.meta
    if "jsonld" in only:
        result["jsonld"], broken = parse_jsonld(parser.jsonld_raw, wanted)
        if broken:
            result["jsonld_unreadable_blocks"] = broken
    for part in ("tables", "headings", "links"):
        if part in only:
            result[part] = getattr(parser, part)
    return result


def decode(body: bytes, header_charset: str | None) -> str:
    sniff = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096], re.I)
    for charset in (header_charset, sniff.group(1).decode("ascii", "replace") if sniff else None, "utf-8"):
        if charset:
            try:
                return body.decode(charset)
            except (LookupError, UnicodeDecodeError):
                continue
    return body.decode("utf-8", "replace")


def fetch(url: str, agent: str) -> tuple[str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "text/html,application/xhtml+xml"})
    with urllib.request.urlopen(request, timeout=30) as response:
        kind = response.headers.get_content_type()
        if "html" not in kind and "xml" not in kind:
            raise ValueError(f"expected HTML, got {kind}")
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("page is larger than 10 MB")
        return decode(body, response.headers.get_content_charset()), response.geturl()


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Extract metadata, JSON-LD, tables, headings and links from one page.")
    ap.add_argument("source", help="URL, HTML file, or - for standard input")
    ap.add_argument("--base", default="", help="base URL for relative links in a local file")
    ap.add_argument("--only", default=",".join(PARTS), help="comma list of: " + ", ".join(PARTS))
    ap.add_argument("--type", help="keep only JSON-LD items of this @type")
    ap.add_argument("--agent", default=robots_check.DEFAULT_AGENT)
    ap.add_argument("--authorized", action="store_true", help="skip robots.txt: own site or written permission")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    only = tuple(p.strip() for p in args.only.split(",") if p.strip())
    if not only or set(only) - set(PARTS):
        print(f"error: --only accepts {', '.join(PARTS)}", file=sys.stderr)
        return 2
    try:
        if re.match("https?://", args.source, re.I):
            if not args.authorized:
                robots, note = robots_check.fetch_robots(robots_check.origin_of(args.source), args.agent)
                verdict = robots_check.check(args.source, args.agent, robots, note)
                if not verdict["allowed"]:
                    print(f"disallowed: {verdict['rule'] or verdict['note']}", file=sys.stderr)
                    return 3
            html, base = fetch(args.source, args.agent)
        else:
            body = sys.stdin.buffer.read() if args.source == "-" else Path(args.source).read_bytes()
            html, base = decode(body, None), args.base
        write_text(args.out, json.dumps(extract(html, base, only, args.type), ensure_ascii=False, indent=2) + "\n")
    except (ValueError, OSError) as exc:  # URLError and HTTPError are OSError subclasses
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
