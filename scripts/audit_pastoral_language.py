#!/usr/bin/env python3
"""Fail closed on pastoral-language patterns Adam rejected.

Covers the authored daily-reading corpus. The wife is not the man's primary
confessional accountability partner, and the reading must not invent fear of
the news. Direct ownership/apology for a wrong done to one's wife remains good
and is intentionally not banned.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READINGS = ROOT / "data" / "readings"

BANS = {
    "invented-news-fear": re.compile(
        r"(?i)\bnews\b[^\n.!?]{0,40}\b(?:frightens?|terrifies?|scares?) (?:me|you)\b"
        r"|\b(?:the news makes|news makes) (?:me|you) (?:afraid|anxious|fearful)\b"
    ),
    "wife-as-confessional-accountability": re.compile(
        r"(?i)\bbring (?:your|my) (?:failures?|failings?|hidden sins?|temptations?) (?:before|to) (?:Maria|your wife|my wife|his wife)\b"
        r"|\bconfess (?:any |every |your |my )?(?:area of )?(?:failings?|failures?|hidden sins?|temptations?|disobedience|compromise) to (?:Maria|your wife|my wife|his wife)\b"
        r"|\b(?:Maria|your wife|my wife|his wife)\b[^\n.!?]{0,60}\b(?:accountability partner|hold (?:me|you|him) accountable)\b"
    ),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dates", nargs="*", help="YYYY-MM-DD; default is all 2026 readings")
    args = ap.parse_args()
    paths = ([READINGS / f"{d}.md" for d in args.dates] if args.dates else
             [p for p in sorted(READINGS.glob("2026-*.md"))
              if re.fullmatch(r"2026-\d{2}-\d{2}\.md", p.name)])
    failures: list[str] = []
    for path in paths:
        if not path.exists():
            failures.append(f"{path.name}: missing")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in BANS.items():
            for hit in pattern.finditer(text):
                line = text.count("\n", 0, hit.start()) + 1
                excerpt = " ".join(hit.group(0).split())[:220]
                failures.append(f"{path.name}:{line}: {label}: {excerpt}")
    if failures:
        print("PASTORAL LANGUAGE FAIL")
        print("\n".join(failures))
        return 1
    print(f"PASTORAL LANGUAGE PASS: {len(paths)} authored day(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
