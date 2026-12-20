#!/usr/bin/env python3
"""
Check a dataset before anyone uses it: schema, volume, null rates and uniqueness.

  python scripts/validate_records.py <data.json|jsonl|csv> [--schema FILE] [--min-records N]
        [--max-null FIELD=RATE ...] [--unique field,field] [--json]

The schema is JSON Schema for ONE record. Supported keywords: type, required, properties, enum, pattern,
minLength, minimum, maximum, items, format (uri, date), additionalProperties (true/false). Anything else is
refused, so a check is never skipped silently. CSV values are text: clean them into JSON first.
Exit code: 0 passes, 1 fails, 2 bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from record_io import load_records, use_utf8

TYPES = {"string": str, "object": dict, "array": list, "boolean": bool, "null": type(None)}
CHECKED = {"type", "required", "properties", "enum", "pattern", "minLength", "minimum", "maximum", "items", "format",
           "additionalProperties"}
NOTES = {"$schema", "$id", "title", "description", "examples", "default", "$comment"}


def type_names(schema: dict) -> list[str]:
    names = schema.get("type", [])
    return [names] if isinstance(names, str) else names


def is_type(value: object, name: str) -> bool:
    if name in ("number", "integer"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        return name == "number" or float(value).is_integer()
    return isinstance(value, TYPES[name])


def check_schema(schema: dict, where: str = "schema") -> None:
    unknown = set(schema) - CHECKED - NOTES
    if unknown:
        raise ValueError(f"{where}: unsupported keyword(s): {', '.join(sorted(unknown))}")
    if schema.get("format") not in (None, "uri", "date"):
        raise ValueError(f"{where}: unsupported format {schema['format']}")
    if not isinstance(schema.get("additionalProperties", True), bool):
        raise ValueError(f"{where}: additionalProperties must be true or false")
    for name in type_names(schema):
        if name not in TYPES and name not in ("number", "integer"):
            raise ValueError(f"{where}: unknown type {name}")
    for name, child in schema.get("properties", {}).items():
        check_schema(child, f"{where}.{name}")
    if "items" in schema:
        check_schema(schema["items"], where + "[]")


def is_iso_date(value: str) -> bool:
    try:
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) and date.fromisoformat(value))
    except ValueError:
        return False


def errors_for(value: object, schema: dict, path: str) -> list[str]:
    names = type_names(schema)
    if names and not any(is_type(value, n) for n in names):
        return [f"{path}: expected {'/'.join(names)}, got {type(value).__name__}"]
    found: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        found.append(f"{path}: {value!r} is not an allowed value")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            found.append(f"{path}: shorter than {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            found.append(f"{path}: does not match {schema['pattern']}")
        if schema.get("format") == "uri" and not (urlsplit(value).scheme and urlsplit(value).netloc):
            found.append(f"{path}: not an absolute URL")
        if schema.get("format") == "date" and not is_iso_date(value):
            found.append(f"{path}: not an ISO date")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            found.append(f"{path}: {value} is below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            found.append(f"{path}: {value} is above {schema['maximum']}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        found += [f"{path}.{n}: missing" for n in schema.get("required", []) if n not in value]
        for name, item in value.items():
            if name in props:
                found += errors_for(item, props[name], f"{path}.{name}")
            elif schema.get("additionalProperties") is False:
                found.append(f"{path}.{name}: unexpected field")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            found += errors_for(item, schema["items"], f"{path}[{i}]")
    return found


def validate(records: list[dict], schema: dict | None, min_records: int, max_null: dict[str, float],
             unique: list[str]) -> dict:
    errors: list[str] = []
    if len(records) < min_records:
        errors.append(f"dataset: {len(records)} records, expected at least {min_records}")
    if schema:
        check_schema(schema)
        for i, record in enumerate(records):
            errors += errors_for(record, schema, f"record {i}")
    fields = sorted({k for r in records for k in r})
    rates = {f: round(sum(r.get(f) in (None, "") for r in records) / len(records), 4) for f in fields}
    for field, limit in max_null.items():
        rate = rates.get(field, 1.0)  # a field no record has is fully empty
        if records and rate > limit:
            errors.append(f"{field}: {rate:.1%} empty, limit {limit:.1%}")
    seen: dict[str, int] = {}
    for i, record in enumerate(records if unique else []):
        key = json.dumps([record.get(u) for u in unique], ensure_ascii=False, default=str)
        if key in seen:
            errors.append(f"record {i}: same {','.join(unique)} as record {seen[key]}")
        else:
            seen[key] = i
    return {"records": len(records), "passed": not errors, "error_count": len(errors), "errors": errors[:100],
            "null_rates": rates}


def parse_limits(items: list[str]) -> dict[str, float]:
    limits = {}
    for item in items:
        field, sep, rate = item.rpartition("=")
        if not sep or not 0 <= float(rate) <= 1:
            raise ValueError(f"--max-null expects FIELD=RATE with a rate from 0 to 1, got {item}")
        limits[field] = float(rate)
    return limits


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Validate a scraped dataset.")
    ap.add_argument("source")
    ap.add_argument("--schema")
    ap.add_argument("--min-records", type=int, default=1)
    ap.add_argument("--max-null", action="append", default=[], metavar="FIELD=RATE")
    ap.add_argument("--unique", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        schema = json.loads(Path(args.schema).read_text(encoding="utf-8")) if args.schema else None
        unique = [u.strip() for u in args.unique.split(",") if u.strip()]
        result = validate(load_records(args.source), schema, args.min_records, parse_limits(args.max_null), unique)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{'PASS' if result['passed'] else 'FAIL'}: {result['records']} records, {result['error_count']} error(s)")
        for err in result["errors"]:
            print(f"  {err}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
