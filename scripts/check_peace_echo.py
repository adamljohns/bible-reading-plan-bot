#!/usr/bin/env python3
"""Evening Peace echo gate (PJG-1201-PEACE1).

Principal 2026-12-01: "Every Evening Peace is supposed to try to tie in
whatever the three things are somehow." The Peace "Reflection for a Man at
Home and in Community" must name that day's Husband, Father, and Citizen
traits (the `trait` field on first / second / third in the per-day JSON).

Usage:
  python3 scripts/check_peace_echo.py 2026-12-02 [2026-12-03 ...]
  python3 scripts/check_peace_echo.py --range 2026-12-02 2026-12-31
Exit 1 and name each day + missing trait when any reflection skips one.
"""
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HDR = "Reflection for a Man at Home and in Community"


def reflection(text: str) -> str:
    s = text.find(HDR)
    if s < 0:
        return ""
    e = text.find("🙏", s)
    return text[s + len(HDR): e if e > 0 else None]


def check(date: str) -> list[str]:
    p = ROOT / f"docs/assets/readings/{date}.json"
    if not p.exists():
        return [f"{date}: no per-day JSON"]
    w = json.loads(p.read_text())["watches"]
    refl = reflection(w["peace"].get("text", "")).lower()
    if not refl:
        return [f"{date}: Peace reflection header missing"]
    misses = []
    for key, role in (("first", "Husband"), ("second", "Father"), ("third", "Citizen")):
        trait = (w[key].get("trait") or "").strip()
        if trait and trait.lower() not in refl:
            misses.append(f"{date}: Peace does not echo {role} trait '{trait}'")
    return misses


def dates_from(argv: list[str]) -> list[str]:
    if argv[:1] == ["--range"] and len(argv) == 3:
        a = dt.date.fromisoformat(argv[1]); b = dt.date.fromisoformat(argv[2])
        return [(a + dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]
    return argv


def main() -> int:
    dates = dates_from(sys.argv[1:])
    if not dates:
        print(__doc__, file=sys.stderr)
        return 2
    misses = [m for d in dates for m in check(d)]
    for m in misses:
        print("FAIL", m)
    if misses:
        print(f"REFUSE: {len(misses)} missing trait echo(es) across {len(dates)} day(s)")
        return 1
    print(f"PASS peace-echo: {len(dates)} day(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
