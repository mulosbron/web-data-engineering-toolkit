#!/usr/bin/env python3
"""
Validate the web-data-engineering-toolkit layout.

Checks:
  * README.md and SKILL.md exist at the root and SKILL.md has name/description frontmatter.
  * agents/, references/, scripts/ and tools/ exist and contain no sub-folders.
  * No file in those folders is empty.
  * Every agent has frontmatter, and every path it lists under references:/scripts:/tools: exists.
  * Every relative Markdown link in README.md, SKILL.md, agents/ and references/ resolves.
  * JSON files in tools/ parse.

Standard library only. Run from anywhere:
  python scripts/validate_toolkit.py [--root PATH] [--allow-temp]
Exit code 1 when any error is found.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FLAT_DIRS = ("agents", "references", "scripts", "tools")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IGNORED_DIRS = {"__pycache__"}


def frontmatter(text: str) -> dict[str, list[str] | str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    data: dict[str, list[str] | str] = {}
    key = None
    for line in text[3:end].splitlines():
        if not line.strip():
            continue
        item = re.match(r"^\s+-\s+(.+)$", line)
        if item and key:
            value = data.setdefault(key, [])
            if isinstance(value, list):
                value.append(item.group(1).strip())
            continue
        pair = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if pair:
            key = pair.group(1)
            data[key] = pair.group(2).strip() if pair.group(2).strip() else []
    return data


def check(root: Path, allow_temp: bool) -> list[str]:
    errors: list[str] = []
    for name in ("README.md", "SKILL.md"):
        if not (root / name).is_file():
            errors.append(f"missing {name}")
    if (root / "temp").exists() and not allow_temp:
        errors.append("temp/ still exists (pass --allow-temp while migrating)")

    for d in FLAT_DIRS:
        folder = root / d
        if not folder.is_dir():
            errors.append(f"missing folder {d}/")
            continue
        for child in folder.iterdir():
            if child.is_dir() and child.name not in IGNORED_DIRS:
                errors.append(f"{d}/{child.name}/ is a sub-folder; keep {d}/ flat")
            elif child.is_file() and child.stat().st_size == 0:
                errors.append(f"{d}/{child.name} is empty")
            if child.name[:1].isdigit():
                errors.append(f"{d}/{child.name} starts with a digit; use a descriptive name without a number prefix")

    skill = root / "SKILL.md"
    if skill.is_file():
        meta = frontmatter(skill.read_text(encoding="utf-8"))
        for key in ("name", "description"):
            if not meta.get(key):
                errors.append(f"SKILL.md frontmatter lacks {key}")

    for agent in sorted((root / "agents").glob("*.md")):
        meta = frontmatter(agent.read_text(encoding="utf-8"))
        if not meta.get("name"):
            errors.append(f"agents/{agent.name}: frontmatter lacks name")
        for key in ("references", "scripts", "tools"):
            value = meta.get(key, [])
            for rel in value if isinstance(value, list) else [value]:
                if rel and not (root / rel).exists():
                    errors.append(f"agents/{agent.name}: {key} entry {rel} does not exist")

    md_files = [root / "README.md", root / "SKILL.md"]
    md_files += sorted((root / "agents").glob("*.md")) + sorted((root / "references").glob("*.md"))
    for md in md_files:
        if not md.is_file():
            continue
        text = re.sub(r"```.*?```", "", md.read_text(encoding="utf-8"), flags=re.S)
        for heading in re.findall(r"^#{1,6}[ \t]+(\d.*)$", text, flags=re.M):
            errors.append(f"{md.relative_to(root).as_posix()}: heading starts with a number: {heading[:60]}")
        for target in LINK_RE.findall(text):
            if re.match(r"^(https?:|mailto:|#)", target):
                continue
            path = target.split("#", 1)[0]
            if path and not (md.parent / path).resolve().exists():
                errors.append(f"{md.relative_to(root).as_posix()}: broken link {target}")

    for js in sorted((root / "tools").glob("*.json")):
        try:
            json.loads(js.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            errors.append(f"tools/{js.name}: invalid JSON ({exc})")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--allow-temp", action="store_true")
    args = ap.parse_args(argv)
    errors = check(args.root.resolve(), args.allow_temp)
    for err in errors:
        print(f"ERROR {err}")
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
