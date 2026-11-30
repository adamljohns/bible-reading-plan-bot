#!/usr/bin/env python3
"""
apply_history_blocks.py — Splice subagent-authored, fact-verified history blocks
back into the readings and rebuild their JSON.

Input: data/history-fixes/<MM>.json, a list of
  {"date":"2026-MM-DD", "block":"<2-4 sentence prose>", "events":[{"year","fact"}]}

For each entry it replaces the day's "🦅 This Day in American History — ..." block
with the new prose (header preserved, regenerated from the date), then rebuilds
that day's per-day JSON.

USAGE
  python3 scripts/apply_history_blocks.py 03            # apply data/history-fixes/03.json
  python3 scripts/apply_history_blocks.py 03 --dry      # show, no write
  python3 scripts/apply_history_blocks.py 01 --only 2026-01-02,2026-01-03 --pages
                                                        # subset; also insert the block into reading pages
"""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from fix_history_day import splice, MONTHNAME

FIXES = REPO / "data" / "history-fixes"
READINGS = REPO / "data" / "readings"


WATCH_HDR = re.compile(r"^(📅\s*)?\w+day, \w+ \d{1,2}(, \d{4})?\s*[—-]\s*\d{4}\s*$")
THIRD_HDR = re.compile(r"^\W{0,4}\s*(?:\d{4}\s*[:—-]?\s*)?Third Watch\b")
PEACE_HDR = re.compile(r"—\s*2100\b.*Evening Peace|^\W{0,4}\s*Evening Peace\b")
SEPARATOR = re.compile(r"^[⸻—–\-\s]*$")


def seed_block(ds, mname, dd, body):
    """Insert a complete history block at the END of the Third Watch.

    PJG-1129-HIST365: works for both layouts.
      * current days: Third Watch ends with '🛡️ Watch Charge:'
      * Jan/Feb legacy days: it ends with a wrapped '⚓ Rudder Steer' paragraph,
        then a '📅 Friday, January 2 — 2100' style date line before '🌙'.
    The block goes after the last content line of the LAST Third Watch section
    (some legacy days carry a duplicated Third Watch), before any trailing
    separator, date line, or blank. Returns False (file untouched) if no
    Third Watch / Evening Peace boundary is found.
    """
    p = READINGS / f"{ds}.md"
    lines = p.read_text().splitlines()
    # Third Watch header: "🕒 Third Watch — …" or mid-Jan "🛡 Third Watch — R.E.S.O.L.U.T.E. …"
    thirds = [i for i, l in enumerate(lines)
              if l.lstrip().startswith("🕒") or THIRD_HDR.match(l.strip())]
    if not thirds:
        return False
    start = thirds[-1]
    # Evening Peace boundary: "🌙 …", or a "📅 … — 2100 🌙 Evening Peace" combined line
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].lstrip().startswith(("🌙", "🌅", "🕖", "🕚"))
                or PEACE_HDR.search(lines[i])), len(lines))
    at = end
    while at - 1 > start and (SEPARATOR.match(lines[at - 1]) or WATCH_HDR.match(lines[at - 1].strip())):
        at -= 1
    if at <= start + 1:
        return False
    lines[at:at] = ["", f"🦅 This Day in American History — {mname} {int(dd)}", body, ""]
    p.write_text("\n".join(lines) + "\n")
    return True


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry" in sys.argv
    if not args:
        sys.exit("usage: apply_history_blocks.py MM [--dry]")
    mm = args[0].zfill(2)
    data = json.loads((FIXES / f"{mm}.json").read_text())
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
        args = [a for a in args if a not in {sys.argv[sys.argv.index("--only") + 1]}]
    applied = 0
    for e in data:
        if only is not None and e["date"] not in only:
            continue
        ds = e["date"]
        block = e["block"].strip()
        # basic sanity: must mention at least one 4-digit year and be prose
        import re
        if not re.search(r"\b(1[6-9]\d\d|20[0-2]\d)\b", block):
            print(f"  {ds}: SKIP — block has no year")
            continue
        dd = ds[8:10]
        if dry:
            print(f"  {ds}: {block[:90]}...")
            continue
        ok = splice(ds, MONTHNAME[int(mm)], dd, block)
        if not ok:
            # PJG-1109-HIST1 / PJG-1129-HIST365: day was never authored with a
            # history block. Write the whole block at the end of the Third Watch
            # (no splice: splice's stop-set does not know legacy date lines).
            ok = seed_block(ds, MONTHNAME[int(mm)], dd, block)
        if ok:
            subprocess.run([sys.executable, "scripts/build_reading_index.py",
                            "histfix", "--date", ds], cwd=REPO, capture_output=True)
            if "--pages" in sys.argv:
                # Surgical: never re-render the whole page here (PJG-1129-HIST365 —
                # full rebuilds drop legacy Jan/Feb content).
                subprocess.run([sys.executable, "scripts/insert_history_html.py", ds],
                               cwd=REPO, check=True, capture_output=True)
            applied += 1
            print(f"  {ds}: ✓")
        else:
            print(f"  {ds}: FAIL — no history header found")
    print(f"\nApplied {applied}/{len(data)} blocks for {mm}.")


if __name__ == "__main__":
    main()
