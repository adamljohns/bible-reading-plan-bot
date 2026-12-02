#!/usr/bin/env python3
"""PJG-1201-FRED2 — flag pre-baked future-day watch MP3s older than the
latest generator lexicon/speech-rule commit.

Watch audio is baked day-prior and can sit in git/R2 for days before it
fires on the Watch. If the narrator's spoken-text post-processing rules
(bin/generate-watch-audio.py apply_spoken_only_rules et al.) change after a
day was baked, that day's MP3 is running on stale pronunciation logic even
though has_audio/mp3-200 live gates still pass (they only check the file
exists, not that it was baked with the current rules).

This is a flag, not an auto-fix: a flagged day needs either a rebake
(FORCE=1 PUSH=1 bin/pj-day-prior-watch-audio equivalent) or a logged ASR
pass proving the changed tokens are still spoken correctly.

Usage:
  bin/check-prebaked-audio-staleness.py [--days N] [--repo PATH]

Exit 0: nothing stale. Exit 1: stale day(s) found (printed to stdout).
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

WATCH_STEMS = ("wisdom", "husband", "father", "citizen", "peace")
# Files whose history defines "the generator's lexicon/speech rules."
# Keep in sync with watch-audio-recovery SKILL.md and deploy doctrine.
GENERATOR_FILES = (
    "bin/generate-watch-audio.py",
    "scripts/generate_reading_local.py",
    "scripts/audit_pastoral_language.py",
)


def git_log1(repo: Path, rel: str) -> str | None:
    out = subprocess.run(
        ["git", "-C", str(repo), "log", "-1", "--format=%H %cI", "--", rel],
        capture_output=True, text=True, check=False,
    ).stdout.strip()
    return out or None


def latest_generator_commit(repo: Path) -> tuple[str, str] | None:
    best: tuple[str, str] | None = None
    for f in GENERATOR_FILES:
        row = git_log1(repo, f)
        if not row:
            continue
        sha, iso = row.split(" ", 1)
        if best is None or iso > best[1]:
            best = (sha, iso)
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14,
                     help="how many future calendar days to check (default 14)")
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    gen = latest_generator_commit(repo)
    if gen is None:
        print("WARN: could not find any generator-file commit; skipping staleness check")
        return 0
    gen_sha, gen_iso = gen
    print(f"latest generator/lexicon commit: {gen_sha} {gen_iso}")

    today = dt.date.today()
    stale: list[str] = []
    for n in range(0, args.days + 1):
        day = today + dt.timedelta(days=n)
        day_s = day.isoformat()
        rows = {}
        for stem in WATCH_STEMS:
            rel = f"docs/assets/audio/readings/{day_s}-{stem}.mp3"
            row = git_log1(repo, rel)
            if row is None:
                continue  # not baked yet — not this check's problem
            sha, iso = row.split(" ", 1)
            rows[stem] = iso
        if not rows:
            continue
        oldest_stem = min(rows, key=lambda k: rows[k])
        oldest_iso = rows[oldest_stem]
        if oldest_iso < gen_iso:
            stale.append(f"{day_s}: {oldest_stem} baked {oldest_iso} < generator {gen_iso}")

    if stale:
        print(f"STALE pre-baked day(s) found ({len(stale)}):")
        for line in stale:
            print(f" - {line}")
        print("Action: rebake (FORCE=1 PUSH=1 bin/pj-day-prior-watch-audio.sh <date>)"
              " or record a passing whisper ASR check on the changed tokens before ship.")
        return 1

    print(f"OK: no pre-baked day in the next {args.days} days predates {gen_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
