#!/usr/bin/env python3
"""
Look at a rendered page with Playwright: status, console errors, failed requests, JSON endpoints and screenshots.

  python scripts/browser_check.py servers
  python scripts/browser_check.py page <url> [--wait-for SELECTOR] [--viewports desktop,tablet,mobile]
                                  [--out-dir DIR] [--reject-cookies] [--headed] [--timeout SECONDS]

`servers` lists local development servers that answer on common ports. `page` opens one URL in a clean browser
context, sends nothing and signs in nowhere. --reject-cookies only presses a "reject" or "necessary only" button.
The JSON endpoints it lists are candidates to request directly instead of scraping the rendered page.
Exit code: 0 ok, 1 page problems found, 2 error.
Needs, for `page`: pip install playwright && python -m playwright install chromium

Adapted from playwright-skill by lackeyjb (MIT). See tools/third-party-notices.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from record_io import use_utf8

PORTS = (3000, 3001, 3002, 4000, 4200, 4321, 5000, 5173, 5174, 8000, 8080, 8081, 8888, 9000)
VIEWPORTS = {"desktop": (1920, 1080), "tablet": (768, 1024), "mobile": (375, 667)}
REJECT = re.compile(r"^\s*(?:reject(?: all)?(?: cookies)?|decline(?: all)?|refuse(?: all)?|deny(?: all)?|"
                    r"(?:use |accept )?only (?:necessary|essential)(?: cookies)?|(?:necessary|essential)(?: cookies)? only|"
                    r"continue without accepting|t\u00fcm\u00fcn\u00fc reddet|reddet)\s*$", re.I)


def probe(port: int) -> dict | None:
    url = f"http://localhost:{port}"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as response:
            return {"url": url, "status": response.status}
    except urllib.error.HTTPError as exc:
        return {"url": url, "status": exc.code}
    except (OSError, ValueError):
        return None


def cmd_servers(args) -> int:
    with ThreadPoolExecutor(len(PORTS)) as pool:
        print(json.dumps([hit for hit in pool.map(probe, PORTS) if hit], indent=2))
    return 0


def reject_cookies(page) -> bool:
    for frame in page.frames:
        button = frame.get_by_role("button", name=REJECT)
        if button.count():
            button.first.click(timeout=3000)
            return True
    return False


def cmd_page(args) -> int:
    if not re.match("https?://", args.url, re.I):
        raise ValueError("expected an http(s) URL")
    sizes = [v.strip() for v in args.viewports.split(",") if v.strip()]
    if not sizes or set(sizes) - set(VIEWPORTS):
        raise ValueError(f"--viewports accepts {', '.join(VIEWPORTS)}")
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise RuntimeError("Playwright is missing: pip install playwright && python -m playwright install chromium") from None
    report: dict = {"url": args.url, "console_errors": [], "page_errors": [], "failed_requests": [], "json_endpoints": [],
                    "screenshots": []}

    def on_response(response) -> None:
        kind = response.headers.get("content-type", "")
        if response.status >= 400 and response.url != args.url:
            report["failed_requests"].append({"url": response.url, "status": response.status})
        elif "json" in kind and response.request.resource_type in ("xhr", "fetch"):
            report["json_endpoints"].append({"method": response.request.method, "url": response.url})

    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch(headless=not args.headed)
            try:
                page = browser.new_context(viewport=dict(zip(("width", "height"), VIEWPORTS[sizes[0]]))).new_page()
                page.set_default_timeout(args.timeout * 1000)
                page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
                page.on("requestfailed", lambda r: report["failed_requests"].append({"url": r.url, "error": r.failure}))
                page.on("response", on_response)
                response = page.goto(args.url, wait_until="load")
                report["status"] = response.status if response else None
                if args.reject_cookies:
                    report["cookies_rejected"] = reject_cookies(page)
                if args.wait_for:
                    page.locator(args.wait_for).first.wait_for(state="visible")
                report["final_url"], report["title"] = page.url, page.title()
                if args.out_dir:
                    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
                    for size in sizes:
                        page.set_viewport_size(dict(zip(("width", "height"), VIEWPORTS[size])))
                        target = Path(args.out_dir, f"{size}.png")
                        page.screenshot(path=str(target), full_page=True)
                        report["screenshots"].append(target.as_posix())
            finally:
                browser.close()
    except Error as exc:
        raise RuntimeError(str(exc).split("\n")[0]) from None
    print(json.dumps(report, ensure_ascii=False, indent=2))
    bad = (report["status"] or 0) >= 400 or report["page_errors"] or report["console_errors"] or report["failed_requests"]
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Inspect a rendered page.")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("servers").set_defaults(fn=cmd_servers)
    p = sub.add_parser("page")
    p.add_argument("url")
    p.add_argument("--wait-for", help="CSS selector that proves the content is there")
    p.add_argument("--viewports", default="desktop")
    p.add_argument("--out-dir", help="save full-page screenshots here")
    p.add_argument("--reject-cookies", action="store_true")
    p.add_argument("--headed", action="store_true")
    p.add_argument("--timeout", type=float, default=30)
    p.set_defaults(fn=cmd_page)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
