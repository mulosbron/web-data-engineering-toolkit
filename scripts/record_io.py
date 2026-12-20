#!/usr/bin/env python3
"""Shared helpers: read and write lists of records as JSON, JSONL or CSV. Standard library only."""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

FORMATS = ("json", "jsonl", "csv")


def guess_format(path: str) -> str:
    suffix = Path(path).suffix.lower().lstrip(".")
    if suffix == "ndjson":
        return "jsonl"
    return suffix if suffix in FORMATS else "json"


def load_records(path: str, fmt: str | None = None) -> list[dict]:
    """Load records from a file, or from standard input when path is '-'."""
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
    fmt = fmt or guess_format(path)
    if fmt == "csv":
        rows: list = list(csv.DictReader(io.StringIO(text, newline="")))
    elif fmt == "jsonl":
        rows = [json.loads(line) for line in text.split("\n") if line.strip()]
    else:
        rows = json.loads(text)
        if isinstance(rows, dict):
            lists = [v for v in rows.values() if isinstance(v, list)]
            if len(lists) != 1:
                raise ValueError("expected a JSON array, or an object holding exactly one array")
            rows = lists[0]
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("expected a list of objects")
    return rows


def field_names(records: list[dict]) -> list[str]:
    """Every key used by any record, in first-seen order."""
    names: dict[str, None] = {}
    for record in records:
        for key in record:
            names.setdefault(key)
    return list(names)


def _csv_cell(value: object, safe: bool) -> object:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if safe and isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def dump_records(records: list[dict], fmt: str, spreadsheet_safe: bool = False) -> str:
    """Serialize records. spreadsheet_safe prefixes text cells that a spreadsheet would run as a formula."""
    if fmt == "json":
        return json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    if fmt == "jsonl":
        return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    out = io.StringIO(newline="")
    names = field_names(records)
    writer = csv.writer(out, lineterminator="\n")
    if names:
        writer.writerow(names)
    for record in records:
        writer.writerow([_csv_cell(record.get(n), spreadsheet_safe) for n in names])
    return out.getvalue()


def use_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def write_text(path: str | None, text: str) -> None:
    if not path or path == "-":
        sys.stdout.write(text)
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


if __name__ == "__main__":
    print(__doc__)
