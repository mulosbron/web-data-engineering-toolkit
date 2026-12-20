#!/usr/bin/env python3
"""
Search and read academic papers through Semantic Scholar and arXiv.

  python scripts/paper_search.py search <query> [--limit N]
  python scripts/paper_search.py detail <id>
  python scripts/paper_search.py citations <id> [--limit N]
  python scripts/paper_search.py arxiv <query> [--limit N]
  python scripts/paper_search.py download <arxiv-id> [--out-dir DIR]
  python scripts/paper_search.py read <file.pdf> [--max-pages N]      (needs: pip install pypdf)

IDs: a DOI, an arXiv ID (2310.06825, cs/0112017), a URL of either, PMID:..., or a Semantic Scholar paper ID.
Output is JSON, except for `read`. S2_API_KEY is optional and raises the Semantic Scholar rate limit.
Exit code: 0 ok, 1 nothing found, 2 error. Standard library only, apart from `read`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, unquote, urlencode

from record_io import use_utf8

S2 = "https://api.semanticscholar.org/graph/v1"
ARXIV_API = "https://export.arxiv.org/api/query"
FIELDS = "paperId,title,abstract,year,venue,citationCount,authors,externalIds,url,openAccessPdf"
ARXIV_NEW = r"\d{4}\.\d{4,5}(?:v\d+)?"
ARXIV_OLD = r"[a-z-]+(?:\.[A-Z]{2})?/\d{7}(?:v\d+)?"
PREFIXES = ("DOI:", "ARXIV:", "MAG:", "ACL:", "PMID:", "PMCID:", "CorpusId:", "URL:")
STOP_WORDS = set("a an and are as at be by for from how in is it not of on or that the this to was what with you".split())
ATOM = {"a": "http://www.w3.org/2005/Atom"}


class LookupFailed(RuntimeError):
    pass


def arxiv_id(text: str) -> str | None:
    text = re.sub(r"(?i)^(?:arxiv:|https?://(?:www\.)?arxiv\.org/(?:abs|pdf|html)/)", "", text.strip())
    text = re.sub(r"\.pdf$", "", text)
    return text if re.fullmatch(f"{ARXIV_NEW}|{ARXIV_OLD}", text) else None


def paper_ref(text: str) -> str:
    """Turn any supported ID into the form Semantic Scholar expects."""
    found = arxiv_id(text)
    if found:
        return "ARXIV:" + re.sub(r"v\d+$", "", found)
    text = unquote(re.sub(r"(?i)^https?://(?:dx\.)?doi\.org/", "", text.strip()))
    if text.startswith("10."):
        return "DOI:" + text
    for prefix in PREFIXES:
        if text.lower().startswith(prefix.lower()):
            return prefix + text[len(prefix):]
    if re.fullmatch(r"[0-9a-f]{40}", text):
        return text
    raise LookupFailed(f"unknown paper ID: {text}. Use a DOI, an arXiv ID or a 40-character Semantic Scholar ID.")


def get(url: str, headers: dict | None = None, binary: bool = False) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "web-data-engineering-toolkit", **(headers or {})})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=120 if binary else 30) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = exc.headers.get("Retry-After", "")
                time.sleep(min(int(wait), 60) if wait.isdecimal() else 2 ** (attempt + 1))
                continue
            if exc.code == 404:
                raise LookupFailed("paper not found") from None
            hint = ". Set S2_API_KEY or try again later" if exc.code == 429 else ""
            raise LookupFailed(f"HTTP {exc.code} from {exc.url.split('?')[0]}{hint}") from None
        except OSError as exc:
            if attempt == 3:
                raise LookupFailed(f"request failed: {exc}") from None
            time.sleep(2 ** attempt)
    raise LookupFailed("retries exhausted")


def s2(path: str, params: dict) -> dict:
    key = os.environ.get("S2_API_KEY")
    return json.loads(get(f"{S2}/{path}?{urlencode(params)}", {"x-api-key": key} if key else None))


def brief(paper: dict) -> dict:
    ids = paper.get("externalIds") or {}
    return {"title": paper.get("title"), "year": paper.get("year"), "venue": paper.get("venue") or None,
            "authors": [a.get("name") for a in paper.get("authors") or []], "citations": paper.get("citationCount"),
            "doi": ids.get("DOI"), "arxiv": ids.get("ArXiv"), "s2_id": paper.get("paperId"), "url": paper.get("url"),
            "open_pdf": (paper.get("openAccessPdf") or {}).get("url") or None, "abstract": paper.get("abstract")}


def parse_atom(xml: bytes) -> list[dict]:
    papers = []
    for entry in ET.fromstring(xml).findall("a:entry", ATOM):
        def text(name: str) -> str:
            return " ".join((entry.findtext(f"a:{name}", "", ATOM)).split())
        url = text("id")
        if "/api/errors" in url:
            raise LookupFailed(f"arXiv: {text('summary')}")
        papers.append({"title": text("title"), "arxiv": url.split("/abs/")[-1], "published": text("published")[:10],
                       "updated": text("updated")[:10],
                       "authors": [a.findtext("a:name", "", ATOM) for a in entry.findall("a:author", ATOM)],
                       "url": url, "abstract": text("summary")})
    return papers


def show(data: object) -> int:
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if data else 1


def cmd_search(args) -> int:
    data = s2("paper/search", {"query": args.query, "limit": args.limit, "fields": FIELDS})
    return show([brief(p) for p in data.get("data") or []])


def cmd_detail(args) -> int:
    path = "paper/" + quote(paper_ref(args.paper_id), safe=":/")
    paper = s2(path, {"fields": FIELDS + ",tldr,references.title,references.year,references.externalIds"})
    result = brief(paper)
    result["tldr_machine_generated"] = (paper.get("tldr") or {}).get("text")
    result["references"] = [{"title": r.get("title"), "year": r.get("year"), "doi": (r.get("externalIds") or {}).get("DOI")}
                            for r in paper.get("references") or []]
    return show(result)


def cmd_citations(args) -> int:
    path = "paper/" + quote(paper_ref(args.paper_id), safe=":/") + "/citations"
    data = s2(path, {"limit": args.limit, "fields": "title,year,venue,citationCount,authors,externalIds,url"})
    return show([brief(item.get("citingPaper") or {}) for item in data.get("data") or []])


def arxiv_query(text: str) -> str:
    """Require every word except those arXiv does not index. Text with field prefixes passes through unchanged."""
    if re.search(r"\b(?:ti|au|abs|cat|all):", text):
        return text
    words = [word for word in re.findall(r"[\w-]+", text) if word.lower() not in STOP_WORDS]
    return " AND ".join(f"all:{word}" for word in words) or f"all:{text}"


def cmd_arxiv(args) -> int:
    query = arxiv_query(args.query)
    xml = get(ARXIV_API + "?" + urlencode({"search_query": query, "max_results": args.limit, "sortBy": "relevance"}))
    return show(parse_atom(xml))


def cmd_download(args) -> int:
    found = arxiv_id(args.paper_id)
    if not found:
        raise LookupFailed(f"not an arXiv ID: {args.paper_id}")
    body = get(f"https://arxiv.org/pdf/{found}", binary=True)
    if not body.startswith(b"%PDF"):
        raise LookupFailed("arXiv did not return a PDF")
    target = Path(args.out_dir) / (found.replace("/", "-") + ".pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    print(target)
    return 0


def cmd_read(args) -> int:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise LookupFailed("reading PDFs needs pypdf: pip install pypdf") from None
    reader = PdfReader(args.pdf)
    pages = [(i, (page.extract_text() or "").strip()) for i, page in enumerate(reader.pages[:args.max_pages], 1)]
    for number, text in pages:
        if text:
            print(f"--- Page {number} ---\n{text}\n")
    if len(reader.pages) > args.max_pages:
        print(f"Stopped after {args.max_pages} of {len(reader.pages)} pages.", file=sys.stderr)
    if not any(text for _, text in pages):
        print("No text layer found. The PDF may be a scan and need OCR.", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Search and read academic papers.")
    sub = ap.add_subparsers(dest="command", required=True)

    def count(text: str) -> int:
        value = int(text)
        if not 1 <= value <= 100:
            raise argparse.ArgumentTypeError("must be between 1 and 100")
        return value

    for name, fn, argument, limited in (("search", cmd_search, "query", True), ("detail", cmd_detail, "paper_id", False),
                                        ("citations", cmd_citations, "paper_id", True),
                                        ("arxiv", cmd_arxiv, "query", True)):
        p = sub.add_parser(name)
        p.add_argument(argument)
        if limited:
            p.add_argument("--limit", type=count, default=10)
        p.set_defaults(fn=fn)
    p = sub.add_parser("download")
    p.add_argument("paper_id")
    p.add_argument("--out-dir", default=".")
    p.set_defaults(fn=cmd_download)
    p = sub.add_parser("read")
    p.add_argument("pdf")
    p.add_argument("--max-pages", type=int, default=10)
    p.set_defaults(fn=cmd_read)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (LookupFailed, OSError, ValueError, ET.ParseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
