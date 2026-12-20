#!/usr/bin/env python3
"""
Check URLs against robots.txt using the RFC 9309 rules (longest match, * and $ wildcards).

  python scripts/robots_check.py <url> [<url> ...] [--agent NAME] [--robots-file FILE] [--json]

A 4xx answer for robots.txt means no restrictions. A 429, a 5xx or a network failure means "do not crawl now".
Exit code: 0 all allowed, 1 at least one URL disallowed, 2 bad input.
robots.txt is one signal only. Site terms, logins and privacy law apply as well.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from record_io import use_utf8

DEFAULT_AGENT = "web-data-engineering-toolkit"
MAX_BYTES = 512 * 1024


def parse_robots(text: str) -> dict:
    """Return {'groups': [{'agents', 'rules': [(allow, path)], 'delay'}], 'sitemaps': [...]}."""
    groups: list[dict] = []
    sitemaps: list[str] = []
    current: dict | None = None
    collecting_agents = False
    for raw in text.lstrip("\ufeff").splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.lower()
        if key == "sitemap":
            sitemaps.append(value)
        elif key == "user-agent":
            if current is None or not collecting_agents:
                current = {"agents": [], "rules": [], "delay": None}
                groups.append(current)
            current["agents"].append(value.lower())
            collecting_agents = True
        elif current is not None and key in ("allow", "disallow"):
            collecting_agents = False
            if value:
                current["rules"].append((key == "allow", value))
        elif current is not None and key == "crawl-delay":
            collecting_agents = False
            try:
                current["delay"] = float(value)
            except ValueError:
                pass
    return {"groups": groups, "sitemaps": sitemaps}


def product_token(agent: str) -> str:
    match = re.match(r"[A-Za-z_-]+", agent.strip())
    return match.group(0).lower() if match else "*"


def rules_for(robots: dict, agent: str) -> tuple[list[tuple[bool, str]], float | None]:
    token = product_token(agent)
    chosen = [g for g in robots["groups"] if token in g["agents"]]
    if not chosen:
        chosen = [g for g in robots["groups"] if "*" in g["agents"]]
    rules = [rule for g in chosen for rule in g["rules"]]
    delays = [g["delay"] for g in chosen if g["delay"] is not None]
    return rules, max(delays) if delays else None


def _normalize(path: str) -> str:
    return quote(unquote(path), safe="/*$?=&;:@!'()+,~%-._")


def _matches(pattern: str, path: str) -> bool:
    anchored = pattern.endswith("$")
    body = _normalize(pattern[:-1] if anchored else pattern)
    regex = ".*".join(re.escape(part) for part in body.split("*"))
    return re.match(regex + ("$" if anchored else ""), path) is not None


def is_allowed(robots: dict, agent: str, url: str) -> tuple[bool, str | None]:
    """Longest matching pattern wins; Allow wins a tie."""
    parts = urlsplit(url)
    if parts.path == "/robots.txt":
        return True, None
    path = _normalize((parts.path or "/") + (f"?{parts.query}" if parts.query else ""))
    best: tuple[int, bool, str] | None = None
    for allow, pattern in rules_for(robots, agent)[0]:
        if _matches(pattern, path):
            candidate = (len(pattern), allow, pattern)
            if best is None or candidate[:2] > best[:2]:
                best = candidate
    if best is None:
        return True, None
    return best[1], f"{'Allow' if best[1] else 'Disallow'}: {best[2]}"


def fetch_robots(origin: str, agent: str, timeout: float = 15) -> tuple[dict | None, str]:
    """Return (parsed robots, note). None means the file could not be read, so crawling must wait."""
    request = urllib.request.Request(origin + "/robots.txt", headers={"User-Agent": agent})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return parse_robots(response.read(MAX_BYTES).decode("utf-8", "replace")), "robots.txt read"
    except urllib.error.HTTPError as exc:
        if 400 <= exc.code < 500 and exc.code != 429:
            return parse_robots(""), f"no robots.txt (HTTP {exc.code})"
        return None, f"robots.txt unavailable (HTTP {exc.code}); treat as disallowed and retry later"
    except OSError as exc:
        return None, f"robots.txt unreachable ({exc}); treat as disallowed and retry later"


def check(url: str, agent: str, robots: dict | None, note: str) -> dict:
    if robots is None:
        return {"url": url, "allowed": False, "rule": None, "crawl_delay": None, "sitemaps": [], "note": note}
    allowed, rule = is_allowed(robots, agent, url)
    return {"url": url, "allowed": allowed, "rule": rule, "crawl_delay": rules_for(robots, agent)[1],
            "sitemaps": robots["sitemaps"], "note": note}


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"not an http(s) URL: {url}")
    return f"{parts.scheme}://{parts.netloc.rsplit('@', 1)[-1]}"


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Check URLs against robots.txt (RFC 9309).")
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--agent", default=DEFAULT_AGENT, help="user agent your crawler sends")
    ap.add_argument("--robots-file", help="use a saved robots.txt instead of fetching one")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    cache: dict[str, tuple[dict | None, str]] = {}
    results = []
    try:
        saved = parse_robots(Path(args.robots_file).read_text(encoding="utf-8")) if args.robots_file else None
        for url in args.urls:
            origin = origin_of(url)
            if saved is not None:
                robots, note = saved, "saved robots.txt"
            else:
                if origin not in cache:
                    cache[origin] = fetch_robots(origin, args.agent)
                robots, note = cache[origin]
            results.append(check(url, args.agent, robots, note))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            delay = f", crawl-delay {r['crawl_delay']:g}s" if r["crawl_delay"] is not None else ""
            print(f"{'ALLOWED   ' if r['allowed'] else 'DISALLOWED'} {r['url']} ({r['rule'] or r['note']}{delay})")
    return 0 if all(r["allowed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
