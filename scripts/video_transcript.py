#!/usr/bin/env python3
"""
Turn YouTube captions, or a local .vtt file, into readable Markdown with a source header.

  python scripts/video_transcript.py fetch <youtube-url | video-id> [--lang en,tr] [--manual-only]
                                     [--timestamps] [--out FILE] [--list]
  python scripts/video_transcript.py clean <file.vtt> [--timestamps] [--out FILE]

`fetch` needs yt-dlp (pip install -U yt-dlp). It reads captions only and never downloads the video.
Captions written by people are preferred over automatic ones.
Exit code: 0 ok, 2 error, 4 no captions in the requested languages.

Adapted from ingest-youtube in adelaidasofia/ai-brain-starter (MIT). See tools/third-party-notices.md.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from record_io import use_utf8, write_text

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
TIMING = re.compile(r"((?:\d+:)?\d{2}:\d{2}[.,]\d{3})\s+-->\s+(?:\d+:)?\d{2}:\d{2}[.,]\d{3}")
WORD_TIMING = re.compile(r"<(?:\d+:)?\d{2}:\d{2}\.\d{3}>")  # only automatic, rolling captions carry these
PARAGRAPH_SECONDS = 45


class NoCaptions(RuntimeError):
    pass


def video_url(text: str) -> str:
    """Accept one video only and rebuild the URL, so no other option or host reaches yt-dlp."""
    parts = urlsplit(text if "://" in text else "")
    host, path = (parts.hostname or "").lower(), [p for p in parts.path.split("/") if p]
    found = ""
    if not parts.scheme:
        found = text
    elif parts.scheme in ("http", "https") and host == "youtu.be":
        found = path[0] if path else ""
    elif parts.scheme in ("http", "https") and host in ("youtube.com", "www.youtube.com", "m.youtube.com",
                                                        "music.youtube.com"):
        if path[:1] == ["watch"]:
            found = parse_qs(parts.query).get("v", [""])[0]
        elif len(path) > 1 and path[0] in ("shorts", "embed", "v", "live"):
            found = path[1]
    if not VIDEO_ID.fullmatch(found):
        raise ValueError("expected the URL or the 11-character ID of one YouTube video")
    return f"https://www.youtube.com/watch?v={found}"


def ytdlp(*args: str) -> str:
    binary = shutil.which("yt-dlp")
    command = [binary] if binary else [sys.executable, "-m", "yt_dlp"]
    done = subprocess.run([*command, "--ignore-config", "--no-warnings", "--skip-download", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if done.returncode != 0:
        raise RuntimeError("yt-dlp failed (update it first: pip install -U yt-dlp): " + done.stderr.strip()[-600:])
    return done.stdout


def pick_track(info: dict, languages: list[str], manual_only: bool) -> tuple[str, str]:
    """Return (language code, 'manual' or 'auto'). An exact code wins over a regional variant."""
    manual = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}
    auto = {} if manual_only else info.get("automatic_captions") or {}
    for kind, tracks in (("manual", manual), ("auto", auto)):
        for language in languages:
            for code in (language, f"{language}-orig", *sorted(c for c in tracks if c.startswith(language + "-"))):
                if code in tracks:
                    return code, kind
    raise NoCaptions(f"no captions for {', '.join(languages)}. Written: {', '.join(sorted(manual)) or 'none'}. "
                     f"Automatic: {len(info.get('automatic_captions') or {})} languages.")


def seconds(stamp: str) -> float:
    total = 0.0
    for part in stamp.replace(",", ".").split(":"):
        total = total * 60 + float(part)
    return total


def parse_vtt(text: str) -> list[tuple[float, str]]:
    """Return (start second, line). Rolling automatic captions repeat the previous line; drop only that overlap."""
    rolling = bool(WORD_TIMING.search(text))
    output: list[tuple[float, str]] = []
    previous: list[str] = []
    for block in re.split(r"\n[ \t]*\n", text.replace("\r\n", "\n").replace("\r", "\n")):
        lines = block.split("\n")
        at = next((i for i, line in enumerate(lines) if TIMING.match(line.strip())), None)
        if at is None:
            continue  # header, NOTE, STYLE and REGION blocks have no timing line
        start = seconds(TIMING.match(lines[at].strip()).group(1))
        shown = []
        for line in lines[at + 1:]:
            line = re.sub(r"<v(?:\.[^\s>]*)?\s+([^>]+)>", r"\1: ", line)  # keep speaker names
            line = " ".join(html.unescape(re.sub(r"<[^>]+>", "", line)).split())
            if line:
                shown.append(line)
        overlap = 0
        if rolling:
            overlap = next((n for n in range(min(len(previous), len(shown)), 0, -1) if previous[-n:] == shown[:n]), 0)
        output += [(start, line) for line in shown[overlap:]]
        if shown:
            previous = shown
    return output


def clock(value: float) -> str:
    total = int(value)
    return f"{total // 3600}:{total // 60 % 60:02}:{total % 60:02}" if total >= 3600 else f"{total // 60}:{total % 60:02}"


def to_paragraphs(lines: list[tuple[float, str]], timestamps: bool) -> str:
    """Start a new paragraph after PARAGRAPH_SECONDS, at a sentence end when the captions have punctuation."""
    paragraphs: list[tuple[float, list[str]]] = []
    for start, line in lines:
        if paragraphs:
            begun, parts = paragraphs[-1]
            ended = parts[-1][-1:] in ".!?\u2026"
            if start - begun < PARAGRAPH_SECONDS or (not ended and start - begun < 2 * PARAGRAPH_SECONDS):
                parts.append(line)
                continue
        paragraphs.append((start, [line]))
    return "\n\n".join((f"[{clock(s)}] " if timestamps else "") + " ".join(parts) for s, parts in paragraphs)


def header(values: dict) -> str:
    return "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in values.items()) + "---\n\n"


def cmd_fetch(args) -> None:
    url = video_url(args.video)
    info = json.loads(ytdlp("--dump-json", "--", url))
    if args.list:
        print(json.dumps({"manual": sorted(info.get("subtitles") or {}),
                          "auto": sorted(info.get("automatic_captions") or {})}, indent=2))
        return
    languages = [code.strip() for code in args.lang.split(",") if code.strip()]
    code, kind = pick_track(info, languages, args.manual_only)
    with tempfile.TemporaryDirectory() as folder:
        ytdlp("--write-subs" if kind == "manual" else "--write-auto-subs", "--sub-langs", re.escape(code),
              "--sub-format", "vtt", "-o", str(Path(folder, "captions.%(ext)s")), "--", url)
        files = list(Path(folder).glob("*.vtt"))
        if not files:
            raise RuntimeError("yt-dlp reported success but wrote no caption file")
        body = to_paragraphs(parse_vtt(files[0].read_text(encoding="utf-8")), args.timestamps)
    day = info.get("upload_date") or ""
    meta = {"source": url, "title": info.get("title"), "channel": info.get("channel") or info.get("uploader"),
            "published": f"{day[:4]}-{day[4:6]}-{day[6:]}" if len(day) == 8 else None,
            "duration_seconds": info.get("duration"), "language": code, "captions": kind, "words": len(body.split())}
    write_text(args.out, header(meta) + body + "\n")


def cmd_clean(args) -> None:
    lines = parse_vtt(Path(args.file).read_text(encoding="utf-8-sig"))
    if not lines:
        raise NoCaptions("no caption text found in the file")
    write_text(args.out, to_paragraphs(lines, args.timestamps) + "\n")


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    ap = argparse.ArgumentParser(description="Turn captions into readable Markdown.")
    sub = ap.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("video")
    fetch.add_argument("--lang", default="en", help="preferred languages, in order")
    fetch.add_argument("--manual-only", action="store_true", help="refuse automatic captions")
    fetch.add_argument("--list", action="store_true", help="show the available caption languages")
    fetch.set_defaults(fn=cmd_fetch)
    clean = sub.add_parser("clean")
    clean.add_argument("file")
    clean.set_defaults(fn=cmd_clean)
    for p in (fetch, clean):
        p.add_argument("--timestamps", action="store_true")
        p.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        args.fn(args)
    except NoCaptions as exc:
        print(f"no captions: {exc}", file=sys.stderr)
        return 4
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
