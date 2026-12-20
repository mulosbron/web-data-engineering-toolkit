#!/usr/bin/env python3
"""
Scan scraper source code for common reliability, safety and politeness problems.

  python scripts/audit_scraper.py <file | folder> [--json] [--min-severity low|medium|high]

Reads .py, .js, .mjs, .cjs, .ts, .jsx, .tsx, .go and .sh files. Findings are leads to verify by reading the code,
not verdicts. Matched secrets are never printed.
Exit code: 0 nothing found, 1 findings, 2 bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from record_io import use_utf8

EXTENSIONS = {".py", ".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx", ".go", ".sh"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "venv", ".venv", "dist", "build", "vendor", "temp"}
ORDER = {"low": 0, "medium": 1, "high": 2}
MAX_BYTES = 1024 * 1024

# (id, severity, pattern, message)
RULES = [(name, severity, re.compile(pattern), message) for name, severity, pattern, message in (
    ("hardcoded-secret", "high",
     r"""(?i)(?:api[_-]?key|token|secret|password|passwd)["']?\s*[:=]\s*["'](?!\$|\{|<|your|xxx|test|example)[^"'\s]{12,}["']""",
     "Looks like a credential in source code. Read it from the environment and rotate it."),
    ("secret-in-url", "high",
     r"(?i)[?&](?:api[_-]?key|token|access_token|key)=(?:\$?\{|['\"]?\s*\+|%s)",
     "Credential placed in a URL, where logs and proxies keep it. Send it in a header."),
    ("tls-verification-off", "high",
     r"(?i)verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|NODE_TLS_REJECT_UNAUTHORIZED",
     "TLS verification is disabled."),
    ("code-execution", "high",
     r"(?<![\w.])(?:eval|exec)\s*\(|new Function\s*\(|shell\s*=\s*True|os\.system\s*\(",
     "Dynamic execution. Scraped text must never reach it."),
    ("access-control-evasion", "high",
     r"(?i)playwright[_-]stealth|puppeteer-extra-plugin-stealth|go-rod/stealth|undetected[_-]chromedriver|solve_cloudflare"
     r"|AutomationControlled|navigator[^\n]{0,20}webdriver|2captcha|anticaptcha",
     "Hides automation or defeats a challenge. Remove it, or get permission or an API."),
    ("login-typed", "medium",
     r"""(?i)\.(?:fill|type)\s*\([^\n]*password""",
     "Password typed by the script. Use a saved session created by the user, or a credential store."),
    ("browser-sandbox-off", "medium", r"--no-sandbox",
     "Browser sandbox disabled. Run as a non-root user instead."),
    ("fixed-wait", "medium",
     r"waitForTimeout\s*\(|wait_for_timeout\s*\(",
     "Fixed wait in a browser script. Wait for a locator, response or URL."),
    ("network-idle", "low", r"networkidle",
     "networkidle is unreliable on pages with polling or analytics. Wait for the content you need."),
    ("generated-selector", "medium",
     r"""["'`][^"'`\n]*\.(?:css|sc|jsx|styles?)-[A-Za-z0-9]{5,}""",
     "Selector uses a generated class name that changes on every build."),
    ("deep-selector", "low",
     r"""["'`][^"'`\n]*(?:>\s*[\w.#:()-]+\s*){4,}""",
     "Long structural selector. Anchor on a role, data attribute or stable class."),
    ("swallowed-error", "medium",
     r"^\s*except\s*:\s*(?:pass)?\s*(?:#.*)?$|except\s+Exception\s*:\s*pass|catch\s*(?:\([^)]*\))?\s*\{\s*\}",
     "Error swallowed. Failures will look like missing data."),
    ("verbose-secret-log", "medium",
     r"(?i)(?:print|console\.log|log\.\w+)\s*\([^\n]*(?:token|api[_-]?key|password|cookie)s?\b[^\n]*\)",
     "May write a credential or session to a log."),
)]
PY_REQUEST = re.compile(r"(?<![\w.])(?:requests|session)\.(?:get|post|put|request|head)\s*\(")


def call_text(text: str, start: int) -> str:
    """The text of a call from its opening parenthesis to the matching one."""
    depth = 0
    for i in range(start, min(len(text), start + 4000)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return text[start:start + 4000]


def scan_text(text: str, path: str) -> list[dict]:
    found = []

    def add(line: int, name: str, severity: str, message: str) -> None:
        found.append({"file": path, "line": line, "rule": name, "severity": severity, "message": message})

    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("#", "//", "*")):
            continue
        for name, severity, pattern, message in RULES:
            if pattern.search(line):
                add(number, name, severity, message)
    if path.endswith(".py"):
        for match in PY_REQUEST.finditer(text):
            call = call_text(text, match.end() - 1)
            if "timeout" not in call and "**" not in call:
                add(text.count("\n", 0, match.start()) + 1, "missing-timeout", "medium",
                    "HTTP call without a timeout can hang forever.")
    if re.search(r"\b429\b", text) and not re.search(r"(?i)retry-after", text):
        line = text[:re.search(r"\b429\b", text).start()].count("\n") + 1
        add(line, "retry-after-ignored", "medium", "Handles 429 without reading Retry-After.")
    return sorted(found, key=lambda f: (f["line"], f["rule"]))


def source_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    files = []
    for folder, dirs, names in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        files += [Path(folder, n) for n in sorted(names) if Path(n).suffix.lower() in EXTENSIONS]
    return files


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Scan scraper code for common problems.")
    ap.add_argument("target", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-severity", choices=tuple(ORDER), default="low")
    args = ap.parse_args(argv)
    if not args.target.exists():
        print(f"error: {args.target} does not exist", file=sys.stderr)
        return 2
    findings, skipped, files = [], [], source_files(args.target)
    for file in files:
        if file.stat().st_size > MAX_BYTES:
            skipped.append(file.as_posix())
            continue
        findings += scan_text(file.read_text(encoding="utf-8", errors="replace"), file.as_posix())
    findings = [f for f in findings if ORDER[f["severity"]] >= ORDER[args.min_severity]]
    findings.sort(key=lambda f: -ORDER[f["severity"]])
    if args.json:
        print(json.dumps({"files_scanned": len(files) - len(skipped), "skipped_large_files": skipped,
                          "findings": findings}, indent=2))
    else:
        for f in findings:
            print(f"{f['severity'].upper():6} {f['file']}:{f['line']} {f['rule']}: {f['message']}")
        print(f"{len(findings)} finding(s) in {len(files) - len(skipped)} file(s)"
              + (f", {len(skipped)} large file(s) skipped" if skipped else ""))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
