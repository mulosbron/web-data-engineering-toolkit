#!/usr/bin/env python3
"""
Clean scraped records with explicit rules. Ambiguous values are reported, never guessed.

  python scripts/clean_records.py <in.json|jsonl|csv|-> --rules rules.json [--out FILE] [--format json|jsonl|csv]
                                  [--report FILE] [--spreadsheet-safe] [--strict]

Rules file (see tools/cleaning-rules-example.json):
  fields:      {name: {type: text|integer|number|price|date|url|rating|phone|boolean, ...options}}
  dedupe_key:  [fields]  records with the same complete key are merged, keeping the fullest one
  keep_raw:    true keeps the original text of converted values in <field>_raw
Options: number/integer/price "decimal": "." or ","; price "currency_field", "default_currency";
         date "order": "MDY" or "DMY"; url "base"; rating "scale".
A value that cannot be converted becomes null, its text moves to <field>_raw, and the report lists it.
Exit code: 0 ok, 1 issues with --strict, 2 bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from record_io import FORMATS, dump_records, guess_format, load_records, use_utf8, write_text

TYPES = ("text", "integer", "number", "price", "date", "url", "rating", "phone", "boolean")
EMPTY = {"", "-", "--", "n/a", "na", "none", "null", "nan", "\u2013", "\u2014"}
# A bare $ or yen sign names several currencies, so neither is listed.
CURRENCIES = (("US$", "USD"), ("C$", "CAD"), ("A$", "AUD"), ("R$", "BRL"), ("\u20ac", "EUR"), ("\u00a3", "GBP"),
              ("\u20b9", "INR"), ("\u20ba", "TRY"))
CODES = {"USD", "EUR", "GBP", "BRL", "JPY", "CNY", "INR", "CAD", "AUD", "TRY", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK"}
MONTHS = "january february march april may june july august september october november december".split()


class Unclear(ValueError):
    """The value cannot be converted without guessing."""


def clean_text(value: str) -> str | None:
    text = unicodedata.normalize("NFC", html.unescape(value))
    text = " ".join(re.sub("[\u200b\u200c\u200d\ufeff]", "", text).split())
    return None if text.lower() in EMPTY else text


def to_number(text: str, decimal: str | None = None) -> float:
    match = re.search(r"[-\u2212]?\s*\d[\d.,'\u2019\s]*", text)
    if not match:
        raise Unclear("no number found")
    if re.search(r"\d", text[match.end():]):
        raise Unclear("more than one number")
    raw = re.sub(r"[\s'\u2019]", "", match.group(0)).replace("\u2212", "-").rstrip(".,")
    if decimal is None:
        marks = [c for c in raw if c in ".,"]
        if len(set(marks)) == 2:
            decimal = marks[-1]
        elif len(marks) == 1:
            whole, fraction = raw.split(marks[0])
            if len(fraction) == 3 and whole.lstrip("-") != "0":
                raise Unclear(f"'{marks[0]}' may be a thousands or a decimal separator; set \"decimal\"")
            decimal = marks[0]
        else:
            decimal = "." if "," in marks else ","
    group = "," if decimal == "." else "."
    whole, _, fraction = raw.partition(decimal)
    mark = re.escape(group)
    grouped = group not in whole or re.fullmatch(rf"-?\d{{1,3}}({mark}\d{{2,3}})*{mark}\d{{3}}", whole)
    if not grouped or group in fraction or decimal in fraction:
        raise Unclear("separators do not form a number")
    return float(whole.replace(group, "") + ("." + fraction if fraction else ""))


def find_currency(text: str) -> str | None:
    for word in re.findall(r"(?<![A-Za-z])[A-Za-z]{3}(?![A-Za-z])", text):
        if word.upper() in CODES:
            return word.upper()
    return next((code for symbol, code in CURRENCIES if symbol in text), None)


def make_date(year: str, month: int, day: str | int) -> str:
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError as exc:
        raise Unclear(str(exc)) from None


def to_date(text: str, order: str | None) -> str:
    iso = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:$|[T ])", text)
    if iso:
        return make_date(iso[1], int(iso[2]), iso[3])
    numeric = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", text)
    if numeric:
        first, second = int(numeric[1]), int(numeric[2])
        if order is None:
            if first <= 12 and second <= 12 and first != second:
                raise Unclear('day and month are ambiguous; set "order"')
            order = "MDY" if second > 12 else "DMY"
        day, month = (first, second) if order == "DMY" else (second, first)
        return make_date(numeric[3], month, day)
    month_first = re.fullmatch(r"([A-Za-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})", text)
    day_first = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]{3,9})\.?,? (\d{4})", text)
    if month_first or day_first:
        name, day, year = month_first.groups() if month_first else (day_first[2], day_first[1], day_first[3])
        name = "sep" if name.lower() == "sept" else name.lower()
        for number, full in enumerate(MONTHS, 1):
            if full.startswith(name):
                return make_date(year, number, day)
    raise Unclear("unknown date format (relative dates and timestamps need the capture time and zone)")


def to_rating(text: str, scale: float | None) -> float:
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:(?:/|out of|of)\s*(\d+))?", text)
    if not match:
        raise Unclear("no rating found")
    top, score = float(match[2] or scale or 0), float(match[1].replace(",", "."))
    if not top or score > top:
        raise Unclear('rating scale unknown or exceeded; set "scale"')
    return round(score / top * 5, 2)


def to_phone(text: str) -> str:
    number = re.split(r"(?i)\s*(?:ext\.?|x)\s*\d", text)[0]
    digits = re.sub(r"\D", "", number)
    if not number.lstrip("( ").startswith("+"):
        raise Unclear("no country code")
    if not 8 <= len(digits) <= 15:
        raise Unclear("unexpected number of digits")
    return "+" + digits


def to_boolean(text: str) -> bool:
    if text.lower() in ("true", "yes", "1", "in stock", "available"):
        return True
    if text.lower() in ("false", "no", "0", "out of stock", "sold out", "unavailable"):
        return False
    raise Unclear("not a yes/no value")


def convert(value: object, rule: dict, record: dict) -> object:
    kind = rule.get("type", "text")
    if value is None or isinstance(value, (dict, list, bool)):
        return value
    if isinstance(value, (int, float)):
        if kind in ("text", "number", "price"):
            return value
        text: str | None = str(value)
    else:
        text = clean_text(str(value))
    if text is None or kind == "text":
        return text
    if kind in ("integer", "number", "price"):
        number = to_number(text, rule.get("decimal"))
        if kind == "integer":
            if number != int(number):
                raise Unclear("not a whole number")
            return int(number)
        target = rule.get("currency_field")
        currency = find_currency(text) or rule.get("default_currency")
        if kind == "price" and target and currency and not record.get(target):
            record[target] = currency
        return number
    if kind == "date":
        return to_date(text, rule.get("order"))
    if kind == "url":
        url = urljoin(rule.get("base", ""), text)
        if urlsplit(url).scheme not in ("http", "https"):
            raise Unclear('not an absolute http(s) URL; set "base"')
        return url
    if kind == "rating":
        return to_rating(text, rule.get("scale"))
    return to_phone(text) if kind == "phone" else to_boolean(text)


def merge_duplicates(records: list[dict], key: list[str]) -> tuple[list[dict], int]:
    """Keep the record with the most filled fields; records with an incomplete key are never merged."""
    position: dict[str, int] = {}
    kept: list[dict] = []
    for record in records:
        values = [record.get(k) for k in key]
        token = json.dumps(values, ensure_ascii=False, sort_keys=True, default=str)
        if any(v is None for v in values):
            kept.append(record)
        elif token not in position:
            position[token] = len(kept)
            kept.append(record)
        else:
            current = kept[position[token]]
            if sum(v is not None for v in record.values()) > sum(v is not None for v in current.values()):
                kept[position[token]] = record
    return kept, len(records) - len(kept)


def check_rules(rules: dict) -> None:
    for name, rule in rules.get("fields", {}).items():
        if rule.get("type", "text") not in TYPES:
            raise ValueError(f"{name}: unknown rule type {rule.get('type')}")
        if rule.get("decimal") not in (None, ".", ","):
            raise ValueError(f'{name}: "decimal" must be "." or ","')
        if rule.get("order") not in (None, "MDY", "DMY"):
            raise ValueError(f'{name}: "order" must be "MDY" or "DMY"')


def clean(records: list[dict], rules: dict) -> tuple[list[dict], dict]:
    check_rules(rules)
    fields, issues, output = rules.get("fields", {}), [], []
    for index, original in enumerate(records):
        record = {k: (clean_text(v) if isinstance(v, str) else v) for k, v in original.items()}
        for name, rule in fields.items():
            if name not in original:
                continue
            value = original[name]
            try:
                record[name] = convert(value, rule, record)
            except Unclear as exc:
                record[name], record[f"{name}_raw"] = None, value
                issues.append({"record": index, "field": name, "value": value, "reason": str(exc)})
                continue
            if rules.get("keep_raw") and rule.get("type", "text") != "text" and record[name] != value:
                record[f"{name}_raw"] = value
        output.append(record)
    merged = 0
    if rules.get("dedupe_key"):
        output, merged = merge_duplicates(output, rules["dedupe_key"])
    return output, {"input": len(records), "output": len(output), "duplicates_merged": merged, "issues": issues}


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Clean scraped records with explicit rules.")
    ap.add_argument("source")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--out")
    ap.add_argument("--format", choices=FORMATS)
    ap.add_argument("--report", help="write the JSON report here instead of standard error")
    ap.add_argument("--spreadsheet-safe", action="store_true", help="neutralize formula-like text in CSV output")
    ap.add_argument("--strict", action="store_true", help="exit 1 when any value could not be converted")
    args = ap.parse_args(argv)
    try:
        rules = json.loads(Path(args.rules).read_text(encoding="utf-8"))
        records, report = clean(load_records(args.source), rules)
        text = dump_records(records, args.format or guess_format(args.out or ""), args.spreadsheet_safe)
        write_text(args.out, text)
        summary = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            write_text(args.report, summary)
        else:
            sys.stderr.write(summary)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 1 if args.strict and report["issues"] else 0


if __name__ == "__main__":
    sys.exit(main())
