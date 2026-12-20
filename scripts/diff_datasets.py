#!/usr/bin/env python3
"""
Compare two captures of the same source and list added, removed and changed records.

  python scripts/diff_datasets.py <old> <new> --key field[,field] [--ignore field,field]
                                  [--max-drop RATE] [--out FILE]

--max-drop 0.3 exits 1 when more than 30% of the old records are gone. That is usually a broken selector or
a block page, not a real change. Records with an empty or repeated key are reported, not compared.
Exit code: 0 ok, 1 drop limit exceeded, 2 bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys

from record_io import load_records, use_utf8, write_text


def index(records: list[dict], key: list[str]) -> tuple[dict[str, dict], list[int]]:
    table: dict[str, dict] = {}
    skipped: list[int] = []
    for i, record in enumerate(records):
        values = [record.get(k) for k in key]
        token = json.dumps(values, ensure_ascii=False, default=str)
        if any(v in (None, "") for v in values) or token in table:
            skipped.append(i)
        else:
            table[token] = record
    return table, skipped


def diff(old: list[dict], new: list[dict], key: list[str], ignore: set[str]) -> dict:
    before, old_skipped = index(old, key)
    after, new_skipped = index(new, key)
    changed = []
    for token, record in after.items():
        previous = before.get(token)
        if previous is None:
            continue
        names = sorted((set(previous) | set(record)) - ignore)
        fields = {f: {"old": previous.get(f), "new": record.get(f)} for f in names if previous.get(f) != record.get(f)}
        if fields:
            changed.append({"key": json.loads(token), "fields": fields})
    added = [r for t, r in after.items() if t not in before]
    removed = [r for t, r in before.items() if t not in after]
    return {"summary": {"old": len(old), "new": len(new), "added": len(added), "removed": len(removed),
                        "changed": len(changed), "drop_rate": round(len(removed) / len(before), 4) if before else 0.0},
            "skipped": {"old": old_skipped, "new": new_skipped},
            "added": added, "removed": removed, "changed": changed}


def names(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Compare two captures of one dataset.")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--key", required=True)
    ap.add_argument("--ignore", default="", help="fields that change on every run, such as scraped_at")
    ap.add_argument("--max-drop", type=float)
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        if not names(args.key):
            raise ValueError("--key needs at least one field")
        result = diff(load_records(args.old), load_records(args.new), names(args.key), set(names(args.ignore)))
        write_text(args.out, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    drop = result["summary"]["drop_rate"]
    if args.max_drop is not None and drop > args.max_drop:
        print(f"drop limit exceeded: {drop:.1%} of the old records are missing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
