#!/usr/bin/env python3
"""
build_reading_index.py — Build the day-keyed reading index (the JSON "API"
layer that PJ's crons and the Watchman form query instead of parsing 365
markdown files).

Outputs:
  docs/assets/reading-index.json          — lightweight master: every date ->
                                             {weekday, page_url, passages, traits,
                                              has_audio per watch, per_day_json url}
  docs/assets/readings/<date>.json         — full per-day payload PJ web_fetches:
                                             each watch's passage, trait, full text,
                                             audio url, and personal-name tokens.

Re-runnable (idempotent), like the inventory builder.
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
try:
    from scripts.reading_audio import resolve_audio_asset
except ModuleNotFoundError:  # direct script execution
    from reading_audio import resolve_audio_asset

REPO = Path(__file__).resolve().parent.parent
READINGS = REPO / "data" / "readings"
AUDIO = REPO / "docs" / "assets" / "audio" / "readings"
OUT_DIR = REPO / "docs" / "assets" / "readings"          # per-day JSON dir
INDEX = REPO / "docs" / "assets" / "reading-index.json"
PLAN = REPO / "docs" / "assets" / "plan-data.js"
SITE = "https://usmcmin.org"

WATCH_ORDER = ["wisdom", "first", "second", "third", "peace"]
WATCH_META = {
    "wisdom": {"time": "0600", "title": "Morning Wisdom",                  "emojis": "🌅☀"},
    "first":  {"time": "0700", "title": "First Watch — The Husband's Post", "emojis": "🕖"},
    "second": {"time": "1100", "title": "Second Watch — The Father's Charge","emojis": "🕚"},
    "third":  {"time": "1500", "title": "Third Watch — The Citizen's Stand", "emojis": "🕒"},
    "peace":  {"time": "2100", "title": "Evening Peace",                    "emojis": "🌙"},
}
# Personal names that a personalized plan would swap out (Adam's household).
PERSONAL_NAMES = ["Maria", "Gideon", "Boaz", "Shiloh"]
# Location names (Adam's) that personalization swaps to the user's hometown/state/country.
# Mostly in the Citizen's Stand (third) watch.
LOCATION_NAMES = ["Fredericksburg", "Virginia", "United States", "America"]

SCRIP_RE = re.compile(r"^\s*📖\s*Scripture\s*[—\-–:]\s*(.+?)\s*$")
REFL_RE = re.compile(r"Reflection.*?[—\-–]\s*([A-Z][^\n]+?)\s*$")

# Robust watch-header detection (2026-06-01). Handles BOTH the modern emoji
# header ("🌅 0600 Morning Wisdom") and the legacy PDF-converted formats
# ("📅 <date> — 0700" / "⏰ First Watch", "🕊 0700 — First Watch", bare
# date-time lines, etc.). The strongest signal is the watch TIME CODE; the
# fallback is a title phrase on an emoji-led line. We never trigger on a bare
# title keyword buried in body prose. See scripts/_dev_robust_split.py for the
# validation harness (365/365 days, 0 mis-slices).
TIME_KEY = {"06": "wisdom", "07": "first", "11": "second", "15": "third", "21": "peace"}
TIME_RE = re.compile(r"(?<!\d)(06|07|11|15|21)[0-5]\d(?!\d)")
DATETIME_LINE_RE = re.compile(r"^[A-Z][a-z]+day,?\s+\w+\s+\d+.*[—–-]\s*(?:06|07|11|15|21)[0-5]\d")
TITLE_PATTERNS = [
    ("wisdom", re.compile(r"morning wisdom", re.I)),
    ("first",  re.compile(r"first watch|husband'?s post|h\.?a\.?²?p\.?p\.?y", re.I)),
    ("second", re.compile(r"second watch|father'?s charge", re.I)),
    ("third",  re.compile(r"third watch|citizen'?s (stand|post)", re.I)),
    ("peace",  re.compile(r"evening peace", re.I)),
]


def load_passages():
    """Pull window.PLAN_DATA entries from plan-data.js."""
    text = PLAN.read_text()
    out = {}
    for m in re.finditer(r'"(\d{4}-\d{2}-\d{2})"\s*:\s*(\{[^}]*\})', text):
        try:
            out[m.group(1)] = json.loads(m.group(2))
        except json.JSONDecodeError:
            pass
    return out


def _classify_line(ln):
    """Return a watch key if this line is a watch header, else None."""
    s = ln.strip()
    if not s:
        return None
    has_emoji = bool(re.match(r"^[^\w\s#>*_\-—–=.\"'(\[]", s))
    is_datetime = bool(DATETIME_LINE_RE.match(s))
    title_key = None
    for key, pat in TITLE_PATTERNS:
        if pat.search(s):
            title_key = key
            break
    mt = TIME_RE.search(s)
    if mt and (has_emoji or title_key or is_datetime):
        return TIME_KEY.get(mt.group(1)) or title_key
    if has_emoji and title_key:
        return title_key
    return None


def split_watches(md_text):
    """Slice a reading into its 5 watches. Robust across the modern emoji
    header format and every legacy PDF-converted variant (time-code first,
    title-phrase fallback). Returns {watch_key: full_text}; only the FIRST
    header of each key starts that watch."""
    lines = md_text.splitlines()
    marks = []
    seen = set()
    for i, ln in enumerate(lines):
        key = _classify_line(ln)
        if key and key not in seen:
            marks.append((i, key))
            seen.add(key)
    if not marks:
        return {}
    marks.sort()
    watches = {}
    for idx, (start, key) in enumerate(marks):
        end = marks[idx + 1][0] if idx + 1 < len(marks) else len(lines)
        body = "\n".join(lines[start:end]).rstrip()
        body = re.sub(r"\n⸻{3,}\s*$", "", body).rstrip()
        body = strip_civic_links_block(body)
        body = strip_version_comment(body)
        watches[key] = body
    return watches


# PJG-1203-PEACECLOSE: the trailing "<!-- version: {...} -->" HTML comment
# (parsed separately into the day's top-level "version" field by
# parse_reading_version()) was leaking into the Evening Peace watch's "text"
# field whenever it sat after the Peace section in the .md -- Peace is the
# last watch, so split_watches() absorbed everything to EOF including the
# comment. Strip it the same way strip_civic_links_block() strips the Citizen
# authoring block, upstream of both JSON and narration consumers.
_TRAILING_VERSION_COMMENT_RE = re.compile(
    r"\n?\s*<!--\s*version:\s*\{.*?\}\s*-->\s*$", re.I | re.S)


def strip_version_comment(watch_text):
    """Remove a trailing version-stamp HTML comment from watch narration/JSON text."""
    return _TRAILING_VERSION_COMMENT_RE.sub("", watch_text).rstrip()


# POP-1203-BRIEF: the optional "🔗 Civic Links" authoring block (Citizen watch
# only) must NEVER reach narration or the per-day JSON "text" field that
# bin/generate-watch-audio.py reads. It is stripped here, upstream of both
# consumers, so this is the single place that has to stay correct.
_CIVIC_LINKS_HEADER_RE = re.compile(r"^\s*(?:[^\w\s\n]+\s*)?Civic Links\b", re.IGNORECASE)


def strip_civic_links_block(watch_text):
    """Remove any authored civic_links block from narration/JSON source text.

    Line-based (not regex-span) so the block's surrounding blank-line
    structure collapses the same way it would if the block had never been
    authored at all -- a day with civic_links and a day without it must
    produce byte-identical narration/JSON text.
    """
    if not watch_text or "Civic Links" not in watch_text:
        return watch_text
    lines = watch_text.split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        if _CIVIC_LINKS_HEADER_RE.match(lines[i]):
            i += 1
            # consume the bullet lines and any blank lines that belong to
            # this block, stopping at the next real content line
            while i < n:
                s = lines[i].strip()
                if not s or s.startswith(("-", "*", "\u2022")):
                    i += 1
                    continue
                break
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out).rstrip()


def extract_passage(watch_text):
    for ln in watch_text.splitlines():
        m = SCRIP_RE.match(ln)
        if m:
            return m.group(1).strip()
    return None


def extract_trait(watch_text):
    for ln in watch_text.splitlines():
        if "Reflection" in ln:
            # take the segment after the LAST em/en-dash (e.g. "... Husband — Protecting" -> "Protecting")
            parts = re.split(r"\s[—–-]\s", ln)
            if len(parts) >= 2:
                return parts[-1].strip()
    return None


def personal_tokens(watch_text):
    return [n for n in PERSONAL_NAMES if re.search(rf"\b{n}\b", watch_text)]


def location_tokens(watch_text):
    return [n for n in LOCATION_NAMES if re.search(rf"\b{re.escape(n)}\b", watch_text)]



# PJG-0010 — day-level version stamp from markdown HTML comments
_STAMP_COMMENT_RE = re.compile(r"<!--\s*stamp:\s*(.*?)\s*-->", re.I | re.S)
_VERSION_COMMENT_RE = re.compile(r"<!--\s*version:\s*(\{.*?\})\s*-->", re.I | re.S)


def parse_reading_version(md_text: str) -> dict:
    """Two-tier version object for per-day JSON (prototype vs MOOP vN)."""
    default = {
        "label": "Original Draft Prototype",
        "status": "prototype",
        "note": "To be reviewed by MOOP and updated",
    }
    if not md_text:
        return dict(default)

    vm = _VERSION_COMMENT_RE.search(md_text)
    if vm:
        try:
            data = json.loads(vm.group(1))
            if isinstance(data, dict) and data.get("label"):
                if str(data.get("label")).strip() == "MOPRA Vision One":
                    return dict(default)
                out = dict(default)
                out.update({k: v for k, v in data.items() if v is not None})
                return out
        except Exception:
            pass

    sm = _STAMP_COMMENT_RE.search(md_text)
    if not sm:
        return dict(default)

    raw = " ".join(sm.group(1).split())
    low = raw.lower()
    if "mopra vision one" in low:
        return dict(default)

    m_ver = re.search(r"MOOP\s+v\s*(\d+(?:\.\d+)?)", raw, re.I)
    if m_ver:
        ver = m_ver.group(1)
        label = f"MOOP v{ver}"
        m_at = re.search(r"reviewed_at:\s*([^·\n]+)", raw, re.I)
        reviewed_at_human = m_at.group(1).strip() if m_at else None
        m_note = re.search(r"(Reviewed and revised by Adam on [^·\n]+)", raw, re.I)
        if m_note:
            note = m_note.group(1).strip()
        elif reviewed_at_human:
            note = f"Reviewed and revised by Adam on {reviewed_at_human}"
        else:
            note = "Reviewed and revised by Adam"
        out = {
            "label": label,
            "status": "moop_v1" if ver.startswith("1") else f"moop_v{ver.replace('.', '_')}",
            "reviewed_by": "Adam",
            "note": note,
        }
        if reviewed_at_human:
            out["reviewed_at_display"] = reviewed_at_human
        # ISO if present
        m_iso = re.search(r"reviewed_at_iso:\s*([^·\s]+)", raw, re.I)
        if m_iso:
            out["reviewed_at"] = m_iso.group(1).strip()
        return out

    if "original draft prototype" in low:
        return dict(default)
    return dict(default)


def build_day(ds, passages):
    md_path = READINGS / f"{ds}.md"
    if not md_path.exists():
        return None
    md = md_path.read_text()
    watches_text = split_watches(md)
    dt = date.fromisoformat(ds)
    plan = passages.get(ds, {})
    plan_map = {"wisdom": "wisdom", "first": "first", "second": "second",
                "third": "third", "peace": "peace"}

    watches = {}
    for key in WATCH_ORDER:
        text = watches_text.get(key)
        mp3 = resolve_audio_asset(AUDIO, ds, key)
        passage = (extract_passage(text) if text else None) or plan.get(plan_map[key])
        watches[key] = {
            "time": WATCH_META[key]["time"],
            "title": WATCH_META[key]["title"],
            "passage": passage,
            "trait": extract_trait(text) if text else None,
            "text": text,
            "has_audio": mp3 is not None,
            "audio_url": f"{SITE}/assets/audio/readings/{mp3.name}" if mp3 else None,
            "personal_tokens": personal_tokens(text) if text else [],
            "location_tokens": location_tokens(text) if text else [],
        }

    version = parse_reading_version(md)
    return {
        "date": ds,
        "weekday": dt.strftime("%A"),
        "day_of_year": dt.timetuple().tm_yday,
        "page_url": f"{SITE}/readings/{ds}.html",
        "watches": watches,
        "version": version,
        # backward-compatible short label for older consumers
        "stamp": version.get("label"),
    }


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("stamp", nargs="?", default="unknown", help="generated_at timestamp")
    ap.add_argument("--date", help="write only this date's per-day JSON (master index always fully rebuilt)")
    args = ap.parse_args()
    stamp = args.stamp
    only = args.date
    passages = load_passages()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    index_days = {}
    cur, end = date(2026, 1, 1), date(2026, 12, 31)
    n_written = 0
    while cur <= end:
        ds = cur.isoformat()
        day = build_day(ds, passages)
        cur += timedelta(days=1)
        if not day:
            continue
        # write per-day json (all days, or just the requested one)
        if only is None or ds == only:
            (OUT_DIR / f"{ds}.json").write_text(json.dumps(day, ensure_ascii=False, indent=1))
            n_written += 1
        # master index entry (lightweight)
        index_days[ds] = {
            "weekday": day["weekday"],
            "page_url": day["page_url"],
            "per_day_json": f"{SITE}/assets/readings/{ds}.json",
            "passages": {k: day["watches"][k]["passage"] for k in WATCH_ORDER},
            "traits": {k: day["watches"][k]["trait"] for k in WATCH_ORDER},
            "has_audio": {k: day["watches"][k]["has_audio"] for k in WATCH_ORDER},
        }

    index = {
        "generated_at": stamp,
        "count": len(index_days),
        "site": SITE,
        "schema": "date -> {weekday, page_url, per_day_json, passages, traits, has_audio}; "
                  "fetch per_day_json for full watch text + audio + personal_tokens",
        "days": index_days,
    }
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1))
    print(f"  ✓ wrote {n_written} per-day JSON + reading-index.json ({len(index_days)} days)")


if __name__ == "__main__":
    main()
