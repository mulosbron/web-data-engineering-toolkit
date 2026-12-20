#!/usr/bin/env python3
"""
Find, inspect and run Apify Actors with a spending limit.

  python scripts/apify_actor.py search <words> [--limit N]
  python scripts/apify_actor.py info <owner/actor>
  python scripts/apify_actor.py run <owner/actor> --input <file | JSON | -> --max-charge USD [--max-items N] [--yes]
                                [--timeout SECONDS] [--out FILE] [--format json|jsonl|csv] [--preview N]
  python scripts/apify_actor.py results <run-id> [--out FILE] [--format ...] [--preview N]
  python scripts/apify_actor.py abort <run-id>

`run` prints its plan and stops. It starts a billed run only with --yes. The token comes from the APIFY_TOKEN
environment variable and is sent as a header, never in a URL. When the local wait ends, the run is aborted so that
it does not keep billing. Which limit an Actor honors depends on its pricing model, so check `info` first.
Exit code: 0 ok, 1 the run did not succeed, 2 bad input or API error. Standard library only.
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
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from record_io import FORMATS, dump_records, guess_format, use_utf8, write_text

FINAL = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}
PAGE = 1000


class ApiError(RuntimeError):
    pass


def api_base() -> str:
    """The real API, or a loopback address for tests. The token never goes anywhere else."""
    base = os.environ.get("APIFY_API_BASE", "https://api.apify.com").rstrip("/")
    if base != "https://api.apify.com" and urlsplit(base).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ApiError("APIFY_API_BASE may only point to a loopback address")
    return base


def call(method: str, path: str, params: dict | None = None, body: object = None, auth: bool = True) -> object:
    query = urlencode({k: v for k, v in (params or {}).items() if v is not None})
    headers = {"User-Agent": "web-data-engineering-toolkit", "Accept": "application/json"}
    token = os.environ.get("APIFY_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    elif auth:
        raise ApiError("APIFY_TOKEN is not set")
    data = None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode("utf-8"), "application/json"
    request = urllib.request.Request(f"{api_base()}/v2/{path}" + (f"?{query}" if query else ""), data=data,
                                     headers=headers, method=method)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # A failed POST may already have started a run, so only a 429 is safe to repeat for it.
            if attempt < 3 and (exc.code == 429 or (exc.code >= 500 and method == "GET")):
                wait = exc.headers.get("Retry-After", "")
                time.sleep(min(int(wait), 60) if wait.isdecimal() else 2 ** attempt)
                continue
            detail = exc.read(2000).decode("utf-8", "replace")
            try:
                detail = json.loads(detail)["error"]["message"]
            except (ValueError, KeyError, TypeError):
                pass
            raise ApiError(f"HTTP {exc.code}: {detail}") from None
        except (OSError, ValueError) as exc:
            raise ApiError(f"request failed: {exc}") from None
    raise ApiError("retries exhausted")


def actor_path(actor: str) -> str:
    if not re.fullmatch(r"[\w.-]+[/~][\w.-]+|[A-Za-z0-9]{10,}", actor):
        raise ApiError(f"expected owner/actor, got {actor}")
    return "acts/" + quote(actor.replace("/", "~"), safe="~")


def run_path(run_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9]+", run_id):
        raise ApiError(f"not a run ID: {run_id}")
    return "actor-runs/" + run_id


def read_input(source: str) -> dict:
    if source == "-":
        text = sys.stdin.read()
    elif source.lstrip().startswith("{"):
        text = source
    else:
        text = Path(source).read_text(encoding="utf-8-sig")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Actor input must be a JSON object")
    return data


def deliver(dataset_id: str, out: str | None, fmt: str | None, preview: int) -> None:
    if not out:
        rows = call("GET", f"datasets/{dataset_id}/items", {"limit": preview, "clean": "true"})
        total = call("GET", f"datasets/{dataset_id}")["data"].get("itemCount")
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        print(f"Showing {len(rows)} of {total} items (the total can lag a few seconds). Use --out for everything.",
              file=sys.stderr)
        return
    rows, offset = [], 0
    while True:
        page = call("GET", f"datasets/{dataset_id}/items", {"limit": PAGE, "offset": offset})
        rows += page
        offset += len(page)
        if len(page) < PAGE:
            break
    write_text(out, dump_records(rows, fmt or guess_format(out)))
    print(f"Saved {len(rows)} records to {out}", file=sys.stderr)


def cmd_search(args) -> int:
    data = call("GET", "store", {"search": " ".join(args.words), "limit": args.limit}, auth=False)["data"]
    for item in data["items"]:
        stats = item.get("stats") or {}
        print(json.dumps({"actor": f"{item.get('username')}/{item.get('name')}", "title": item.get("title"),
                          "pricing": (item.get("currentPricingInfo") or {}).get("pricingModel"),
                          "users_30_days": stats.get("totalUsers30Days"),
                          "description": (item.get("description") or "")[:200]}, ensure_ascii=False))
    return 0


def cmd_info(args) -> int:
    path = actor_path(args.actor)
    actor = call("GET", path, auth=False)["data"]
    try:
        build = call("GET", path + "/builds/default", auth=False)["data"]
    except ApiError as exc:
        build = {}
        print(f"input schema unavailable: {exc}", file=sys.stderr)
    schema = (build.get("actorDefinition") or {}).get("input") or build.get("inputSchema")
    if isinstance(schema, str):
        schema = json.loads(schema)
    pricing = actor.get("pricingInfos") or []
    print(json.dumps({"actor": args.actor, "title": actor.get("title"), "description": actor.get("description"),
                      "deprecated": actor.get("isDeprecated", False), "pricing": pricing[-1] if pricing else None,
                      "input_schema": schema}, ensure_ascii=False, indent=2))
    return 0


def cmd_run(args) -> int:
    path, payload = actor_path(args.actor), read_input(args.input)
    plan = {"actor": args.actor, "input": payload, "max_charge_usd": args.max_charge, "max_items": args.max_items,
            "timeout_seconds": args.timeout, "output": args.out or f"preview of {args.preview}"}
    if not args.yes:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        print("Not started. Confirm the plan with the user, then add --yes. This run is billed.", file=sys.stderr)
        return 0
    run = call("POST", path + "/runs", {"maxTotalChargeUsd": args.max_charge, "maxItems": args.max_items,
                                        "timeout": args.timeout}, payload)["data"]
    run_id = run["id"]
    print(f"Run {run_id} started: https://console.apify.com/actors/runs/{run_id}", file=sys.stderr)
    deadline, status = time.monotonic() + args.timeout + 30, run["status"]
    try:
        while status not in FINAL and time.monotonic() < deadline:
            run = call("GET", run_path(run_id), {"waitForFinish": 20})["data"]
            status = run["status"]
            if status not in FINAL:
                time.sleep(args.poll)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
    if status not in FINAL:
        call("POST", run_path(run_id) + "/abort")
        print(f"Run aborted. Partial data: results {run_id}", file=sys.stderr)
        return 1
    print(f"Status {status}, cost so far: {run.get('usageTotalUsd')} USD", file=sys.stderr)
    if status != "SUCCEEDED":
        print(f"{run.get('statusMessage') or ''} Partial data: results {run_id}".strip(), file=sys.stderr)
        return 1
    deliver(run["defaultDatasetId"], args.out, args.format, args.preview)
    return 0


def cmd_results(args) -> int:
    run = call("GET", run_path(args.run_id))["data"]
    print(f"Status {run['status']}", file=sys.stderr)
    deliver(run["defaultDatasetId"], args.out, args.format, args.preview)
    return 0


def cmd_abort(args) -> int:
    print(call("POST", run_path(args.run_id) + "/abort")["data"]["status"])
    return 0


def positive(kind):
    def parse(text: str):
        value = kind(text)
        if value <= 0:
            raise argparse.ArgumentTypeError("must be greater than zero")
        return value
    return parse


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Find, inspect and run Apify Actors with a spending limit.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("search")
    p.add_argument("words", nargs="+")
    p.add_argument("--limit", type=positive(int), default=10)
    p.set_defaults(fn=cmd_search)
    p = sub.add_parser("info")
    p.add_argument("actor")
    p.set_defaults(fn=cmd_info)
    run = sub.add_parser("run")
    run.add_argument("actor")
    run.add_argument("--input", required=True, help="JSON file, inline JSON object, or -")
    run.add_argument("--max-charge", type=positive(float), required=True, metavar="USD")
    run.add_argument("--max-items", type=positive(int))
    run.add_argument("--timeout", type=positive(int), default=600)
    run.add_argument("--poll", type=float, default=2, help=argparse.SUPPRESS)
    run.add_argument("--yes", action="store_true", help="start the billed run")
    run.set_defaults(fn=cmd_run)
    results = sub.add_parser("results")
    results.add_argument("run_id")
    results.set_defaults(fn=cmd_results)
    for p in (run, results):
        p.add_argument("--out")
        p.add_argument("--format", choices=FORMATS)
        p.add_argument("--preview", type=positive(int), default=5)
    p = sub.add_parser("abort")
    p.add_argument("run_id")
    p.set_defaults(fn=cmd_abort)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (ApiError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
