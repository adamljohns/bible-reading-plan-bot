#!/usr/bin/env python3
"""
Render data/readings/<date>.md  ->  docs/readings/<date>.html
(static, noindex, dark+gold theme matching chronological.html)

This is the MD-input renderer. It is INDEPENDENT of the older
build_reading_page.py (which consumed a structured JSON shape and
rendered the 2026-03-01 prototype). The .md format is what Adam writes
and what the PDF-converter produces, so this is the path going forward.

USAGE
  python3 scripts/build_reading_page_from_md.py 2026-01-01
  python3 scripts/build_reading_page_from_md.py --all
  python3 scripts/build_reading_page_from_md.py --date-range 2026-01-01 2026-02-28

PARSER ACCEPTS THREE WATCH-HEADER VARIANTS
  Format A (canonical, 2026-05-23.md):    "🌅 0600 Morning Wisdom"
  Format B (Jan 1 first conversion):      "Thursday, January 1" then "🌅 0600 Morning Wisdom"
  Format C (PDF auto-convert, Jan/Feb):   "📅 Sunday, February 15, 2026 — 0600"
                                          then "🌅 Morning Wisdom — [intro]"

OUTPUT
  Six tabs: All / Wisdom / Husband / Father / Citizen / Peace
  Sticky tab bar, URL hash persists, one watch visible at a time
  Audio slot per watch (graceful fallback when mp3 absent)
  Personalization placeholders preserved ({{name}}, {{wife}}, {{children}})

CIVIC LINKS (POP-1203-BRIEF, optional, Citizen/third watch only)
  Preacher John authors, Sheriff Roy verifies officials before any day ships.
  Add a bullet block headed "🔗 Civic Links" anywhere inside the Third Watch
  body (after the resolute reflection is the natural spot). One bullet per
  official, pipe-separated fields:

    🔗 Civic Links
    - mention: "the mayor of Fredericksburg" | name: Kerry Devine | office: Mayor of Fredericksburg | type: resolute_profile | url: https://usmcmin.com/candidates/va/kerry-devine.html

  Rules enforced at build time (CivicLinkError fails the build with a clear
  message, it does not degrade silently):
    - type is exactly resolute_profile or government_page.
    - resolute_profile url must start https://usmcmin.com/candidates/
    - government_page url must be https on a .gov host or
      va-fredericksburg.civicplus.com
    - mention, name, office, type, url are all required
    - mention must appear in that watch's reading text
  With no "🔗 Civic Links" block, page output is byte-identical to a day with
  no civic_links. Rendered as a small "Pray for them by name" block under the
  Citizen reading — name, office, and a neutral "View profile" or
  "Official page" link. No score/grade/rating wording.
  The block is stripped out of the narration/JSON text by
  scripts/build_reading_index.py BEFORE bin/generate-watch-audio.py ever
  sees it — it must never enter narration or disturb word highlighting.
"""
import re
import sys
import argparse
from pathlib import Path
try:
    from scripts.reading_audio import resolve_audio_asset, validate_audio_render
except ModuleNotFoundError:  # direct script execution
    from reading_audio import resolve_audio_asset, validate_audio_render
from html import escape
from datetime import datetime
import json

REPO = Path(__file__).resolve().parent.parent
DATA_DIR = REPO / "data" / "readings"
OUT_DIR = REPO / "docs" / "readings"

# Watch metadata, in time order
WATCHES = [
    {"key": "wisdom",  "time": "0600", "title": "Morning Wisdom",                 "emoji": "🌅", "prayer_default": "Prayer",                  "command_default": "Watch Charge"},
    {"key": "husband", "time": "0700", "title": "First Watch — The Husband's Post",  "emoji": "🕖", "prayer_default": "Prayer from the Husband's Post", "command_default": "Watch Charge"},
    {"key": "father",  "time": "1100", "title": "Second Watch — The Father's Charge", "emoji": "🕚", "prayer_default": "Prayer from the Father's Watch",  "command_default": "Watch Charge"},
    {"key": "citizen", "time": "1500", "title": "Third Watch — The Citizen's Stand",  "emoji": "🕒", "prayer_default": "Prayer from the Bridge",    "command_default": "The Charge"},
    {"key": "peace",   "time": "2100", "title": "Evening Peace",                    "emoji": "🌙", "prayer_default": "Prayer from the Wardroom",  "command_default": "The Charge"},
]
WATCH_BY_TIME = {w["time"]: w for w in WATCHES}
WATCH_BY_KEY  = {w["key"]:  w for w in WATCHES}

# Map a header-line keyword to a watch key (lowercased compare)
TITLE_KEYWORDS = {
    "morning wisdom":     "wisdom",
    "husband's post":     "husband",
    "first watch":        "husband",
    "father's charge":    "father",
    "second watch":       "father",
    "citizen's stand":    "citizen",
    "third watch":        "citizen",
    "evening peace":      "peace",
}

# Robust watch-header detection (2026-06-01) — shared logic with
# build_reading_index.py. Keys on the watch TIME CODE first (06/07/11/15/21xx),
# with a title-phrase fallback on emoji-led lines. Handles every legacy
# PDF-converted header variant (📅/⏰ two-line, 🕊/🕛/🛡 emoji, bare date-time).
_TIME_KEY_HTML = {"06": "wisdom", "07": "husband", "11": "father", "15": "citizen", "21": "peace"}
_TIME_RE = re.compile(r"(?<!\d)(06|07|11|15|21)[0-5]\d(?!\d)")
_DATETIME_LINE_RE = re.compile(r"^[A-Z][a-z]+day,?\s+\w+\s+\d+.*[—–-]\s*(?:06|07|11|15|21)[0-5]\d")


def _robust_boundary_key(line):
    """Return the watch key if this line is a watch header, else None."""
    s = line.strip()
    if not s:
        return None
    has_emoji = bool(re.match(r"^[^\w\s#>*_\-—–=.\"'(\[]", s))
    is_dt = bool(_DATETIME_LINE_RE.match(s))
    sl = s.lower()
    title_key = None
    for phrase, key in TITLE_KEYWORDS.items():
        if phrase in sl:
            title_key = key
            break
    mt = _TIME_RE.search(s)
    if mt and (has_emoji or title_key or is_dt):
        return _TIME_KEY_HTML.get(mt.group(1)) or title_key
    if has_emoji and title_key:
        return title_key
    return None

# Section markers — keyword-driven (any leading emoji/whitespace/markdown accepted).
# Emoji handling in Python regex is fragile because most are multi-codepoint
# sequences (ZWJ joined, variation selectors, skin tones). So we lead with a
# permissive prefix `^\s*\S*\s*` that swallows any leading emoji glyph, then
# match the distinctive English keyword. This is more robust than enumerating
# every emoji variant Adam/ChatGPT/the PDF converter might pick.
P = r"^\s*(?:\S+\s+)?(?:\*\*\s*)?"   # optional leading emoji token + optional **

# `P` matches an optional leading emoji/punct token + optional whitespace + optional **.
# Critical: single token only (no nested quantifiers) to prevent catastrophic backtracking.
# A "token" here = one run of non-alpha non-whitespace characters (one emoji or ⸻ block).
P = r"^\s*(?:[^\w\s\n]+\s+)?(?:\*\*\s*)?"

SECTION_PATTERNS = [
    # key,             regex
    ("scripture",      rf"{P}Scripture\s*[—\-–:]"),                              # "📖 Scripture — John 1:1-18"
    ("scripture_alt",  r"^\s*📖\s*(?:\*\*)?\s*[A-Z0-9]"),                         # "📖 Proverbs 25:15-28"  (no 'Scripture')
    ("context",        rf"{P}(?:Context Summary|Briefing Summary|Briefing|Field Notes|Situation Report)\b"),
    ("real_man",       rf"{P}Reflection for a REAL MAN\b"),
    ("happy",          rf"{P}Reflection for Your Wife\b"),
    ("fulfilled",      rf"{P}Reflection for Your Children\b"),
    ("resolute",       rf"{P}Reflection for a R\.?E\.?S\.?O\.?L\.?U\.?T\.?E\.?\s*Citizen\b"),
    ("history",        rf"{P}This Day in American History\b"),
    ("evening_ref",    rf"{P}Reflection for a Man\b"),
    ("application",    rf"{P}Personal\s+Application\b"),
    ("prayer",         rf"{P}Prayer(?:\s+from\s+the\s+\w+)?\s*$"),                 # heading line, not prose
    ("prayer_alt",     r"^\s*🙏\s*(?:\*\*)?\s*Prayer"),                            # belt-and-suspenders
    ("helm",           r"^\s*[⚓🛡🔑🕊]️?\s*(?:\*\*)?\s*(?:Watch Charge|The Charge|Helm Command|Rudder Steer|Set Sail|Course Correction|Steady As She Goes|Night Orders|Wisdom Key|Wise Takeaway|Key to Wisdom|Word to the Wise|Wisdom to Carry|Prompt for Peace|Peaceful Focus|Evening Reminder|Rest in This|Peace to Carry)\b"),
    # POP-1203-BRIEF: optional Citizen-watch civic links block (Preacher John
    # authors, Sheriff Roy verifies). Header "🔗 Civic Links" must be its own
    # section so it never bleeds into the resolute reflection or the Helm
    # Command, and so build_reading_index.py can strip it cleanly before the
    # narration/JSON text is built.
    ("civic_links",    rf"{P}Civic Links\b"),
]
SECTION_REGEX = [(key, re.compile(rx, re.IGNORECASE)) for key, rx in SECTION_PATTERNS]

# Expected order of watch keys for inference fallback
WATCH_ORDER = ["wisdom", "husband", "father", "citizen", "peace"]


# ────────────────────────────────────────────────────────────────────────
# PARSING
# ────────────────────────────────────────────────────────────────────────

def split_into_watches(text):
    """Yield (watch_key, intro_line, body_lines) for each detected watch in time order.

    A watch boundary is any of:
      - line matching Format C:  📅 ... — 0600|0700|1100|1500|2100
      - line matching Format A:  emoji + time + watch title  (e.g. "🌅 0600 Morning Wisdom")
      - line matching Format B:  emoji + time on its own (e.g. "🌅 0600 Morning Wisdom" after a date line)
    """
    lines = text.splitlines()

    # Pass 1 — find watch-header boundaries via the robust classifier (handles
    # modern + every legacy format). Only the FIRST header of each key counts.
    boundaries = []  # list of (line_idx, watch_key, title_emoji_line_idx)
    seen_keys = set()
    for i, line in enumerate(lines):
        key = _robust_boundary_key(line)
        if key and key not in seen_keys:
            boundaries.append((i, key, i))
            seen_keys.add(key)

    if not boundaries:
        return []

    # Pass 1.5 — INFER MISSING WATCH BOUNDARIES
    # If a slice between two consecutive boundaries contains MORE THAN ONE
    # '📖 Scripture' marker, that means a watch boundary line was dropped during
    # PDF conversion. Split at each additional scripture and assign the missing
    # slot from WATCH_ORDER between the bracketing keys.
    scripture_re = re.compile(r"^\s*📖\s*(?:Scripture|\*\*)", re.IGNORECASE)
    inferred = []
    for idx, (start, key, _) in enumerate(boundaries):
        end = boundaries[idx + 1][0] if idx + 1 < len(boundaries) else len(lines)
        # Find all scripture markers in this slice
        scrip_idxs = [i for i in range(start + 1, end) if scripture_re.match(lines[i])]
        inferred.append((start, key))
        if len(scrip_idxs) <= 1:
            continue
        # Determine the missing watch keys between THIS one and the NEXT boundary
        next_key = boundaries[idx + 1][1] if idx + 1 < len(boundaries) else None
        try:
            cur_pos = WATCH_ORDER.index(key)
        except ValueError:
            continue
        next_pos = WATCH_ORDER.index(next_key) if next_key in WATCH_ORDER else len(WATCH_ORDER)
        gap_keys = WATCH_ORDER[cur_pos + 1:next_pos]
        # Pair extra scriptures (those after the first) with missing keys
        for j, scrip_i in enumerate(scrip_idxs[1:]):
            if j >= len(gap_keys):
                break
            inferred.append((scrip_i, gap_keys[j]))
    inferred.sort(key=lambda t: t[0])
    boundaries = [(s, k, s) for s, k in inferred]

    # Pass 2 — slice each watch's body
    watches = []
    for idx, (start, key, header_idx) in enumerate(boundaries):
        end = boundaries[idx + 1][0] if idx + 1 < len(boundaries) else len(lines)
        body = lines[start + 1:end]

        # Detect intro line: first non-empty content line that is NOT a section marker.
        intro = ""
        body_start_offset = 0
        for j, raw in enumerate(body):
            s = raw.strip()
            if not s:
                body_start_offset = j + 1
                continue
            # If the line starts with a watch-title emoji + watch name (Format C: "🌅 Morning Wisdom — intro"),
            # split title from intro.
            m = re.match(r"^\s*[🌅🕖🕚🕒🌙☀]\s*(.+)$", raw)
            if m:
                rest = m.group(1).strip()
                # Strip the watch title prefix if present
                # e.g. "Morning Wisdom — gentle answer ..."
                for kw, kkey in TITLE_KEYWORDS.items():
                    pat = re.compile(r"^\s*" + re.escape(kw) + r"\b\s*(?:—|-|:)?\s*", re.IGNORECASE)
                    rest2 = pat.sub("", rest, count=1)
                    if rest2 != rest:
                        rest = rest2
                        break
                if rest:
                    intro = rest
                body_start_offset = j + 1
                break
            # If line is a section marker, no intro
            if any(rx.search(raw) for _, rx in SECTION_REGEX):
                body_start_offset = j
                break
            # Otherwise it's an intro paragraph line
            intro = s
            body_start_offset = j + 1
            break

        body_lines = body[body_start_offset:]
        watches.append((key, intro, body_lines))
    return watches


def parse_sections(body_lines):
    """Given the body of one watch (excluding header + intro), return ordered list
    of (section_key, raw_marker_line, content_lines) where content_lines do NOT include
    the marker line itself."""
    # Find section starts
    starts = []  # (line_idx, key)
    for i, line in enumerate(body_lines):
        for key, rx in SECTION_REGEX:
            if rx.search(line):
                # Avoid double-detect of scripture vs scripture_alt — first match wins
                starts.append((i, key, line))
                break

    sections = []
    for idx, (start, key, marker_line) in enumerate(starts):
        end = starts[idx + 1][0] if idx + 1 < len(starts) else len(body_lines)
        content = body_lines[start + 1:end]
        # Drop only leading ⸻ / --- separator lines and blank lines
        while content and (not content[0].strip() or content[0].strip() in ("⸻", "---")):
            content.pop(0)
        while content and (not content[-1].strip() or content[-1].strip() in ("⸻", "---")):
            content.pop()
        sections.append((key, marker_line, content))
    return sections


def extract_scripture_ref(marker_line):
    """From a scripture marker line, extract the reference (everything after '— ' or after the first ':' / leading bold).
    Examples:
      "📖 Scripture — John 1:1–18"               -> "John 1:1–18"
      "📖 **Proverbs 25:15-28**"                  -> "Proverbs 25:15-28"
      "📖 Scripture — Proverbs 15:1–15"           -> "Proverbs 15:1–15"
    """
    s = marker_line.strip()
    s = re.sub(r"^📖\s*", "", s)
    s = re.sub(r"^\*\*|\*\*$", "", s)
    s = re.sub(r"^Scripture\s*[—\-–:]\s*", "", s, flags=re.IGNORECASE)
    # strip any trailing bold/italic markers
    s = s.strip().strip("*").strip()
    return s


def extract_real_man_trait(marker_line):
    """From a REAL MAN reflection marker, pull the trait.
    'Reflection for a REAL MAN — Manages Faithfully'   -> 'Manages Faithfully'
    """
    m = re.search(r"REAL MAN\b\s*[—\-–:]\s*(.+?)\s*(?:\*\*|$)", marker_line, re.IGNORECASE)
    return m.group(1).strip() if m else ""


def extract_virtue(marker_line, framework):
    """For HAPPY / FULFILLED / RESOLUTE — pull the trait letter + virtue name when present.
    Returns (letter, virtue) or (None, "")"""
    # Common shapes:
    #   "❤️ Reflection for Your Wife — H.A.P.P.Y. Husband — Protecting"
    #   "❤️ Reflection for Your Wife — HAPPY (Honest)"
    #   "❤️ Reflection for Your Wife (Honest)"
    s = marker_line.strip()
    # Try "— <trait>" at end
    m = re.search(r"[—\-–]\s*([A-Z][a-zA-Z]+)\s*$", s)
    if m:
        v = m.group(1)
        return (v[0].upper(), v)
    # Try parenthetical
    m = re.search(r"\(([A-Z][a-zA-Z]+)\)", s)
    if m:
        v = m.group(1)
        return (v[0].upper(), v)
    return (None, "")


# ────────────────────────────────────────────────────────────────────────
# RENDERING — HTML PIECES
# ────────────────────────────────────────────────────────────────────────

def md_to_html_lines(content_lines):
    """Convert a content block to safe HTML paragraphs.
    Blank lines separate paragraphs. Strips trailing ⸻ separators."""
    paragraphs = []
    current = []
    for line in content_lines:
        s = line.rstrip()
        if not s.strip():
            if current:
                paragraphs.append(current)
                current = []
            continue
        if s.strip() in ("⸻", "---", "—"):
            if current:
                paragraphs.append(current)
                current = []
            continue
        current.append(s)
    if current:
        paragraphs.append(current)

    out = []
    for para in paragraphs:
        joined = "<br>".join(escape(line) for line in para)
        # render simple **bold** -> <strong>
        joined = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", joined)
        out.append(f"<p>{joined}</p>")
    return "\n".join(out)


def render_scripture_block(marker_line, content_lines):
    """Render Scripture as poetic sense-lines preserved (each line a separate <p>),
    grouping stanzas around blank lines."""
    ref = extract_scripture_ref(marker_line)
    # Render scripture: preserve line breaks within stanzas, blank lines = new <p> stanza
    stanzas = []
    current = []
    for line in content_lines:
        if not line.strip():
            if current:
                stanzas.append(current)
                current = []
            continue
        current.append(line.rstrip())
    if current:
        stanzas.append(current)

    body = []
    for st in stanzas:
        if len(st) == 1:
            body.append(f"<p>{escape(st[0])}</p>")
        else:
            joined = "<br>".join(escape(l) for l in st)
            body.append(f'<p class="stanza">{joined}</p>')

    return f"""<div class="scripture">
<div class="scripture-ref">📖 {escape(ref)}</div>
<div class="scripture-text">
{chr(10).join(body)}
</div>
</div>"""


def render_section(label_emoji, label_text, content_html, extra_class=""):
    cls = f"section {extra_class}".strip()
    return f"""<div class="{cls}">
<div class="section-label">{label_emoji} {escape(label_text)}</div>
{content_html}
</div>"""


def render_prayer(content_lines, title="Prayer"):
    body = md_to_html_lines(content_lines)
    return f"""<div class="prayer">
<div class="prayer-title">🙏 {escape(title)}</div>
{body}
</div>"""


def render_helm(marker_line, content_lines):
    """Helm Command / Rudder Steer line — may wrap to additional content lines.
    Always concatenate marker_line tail + content_lines for full command text."""
    s = marker_line.strip()
    m = re.match(r"^\s*[⚓🛡🔑🕊]️?\s*(?:\*\*)?\s*(Watch Charge|The Charge|Helm Command|Rudder Steer|Set Sail|Course Correction|Steady As She Goes|Night Orders|Wisdom Key|Wise Takeaway|Key to Wisdom|Word to the Wise|Wisdom to Carry|Prompt for Peace|Peaceful Focus|Evening Reminder|Rest in This|Peace to Carry)\s*(?:\*\*)?\s*[:\-—]?\s*(.*)$",
                 s, re.IGNORECASE)
    if m:
        raw_label = m.group(1)
        # PJG-0009: display locked label; never ship Helm/Rudder branding
        if raw_label.lower() in ("helm command", "rudder steer", "the charge", "set sail", "course correction", "steady as she goes", "night orders"):
            label = "Watch Charge"
        else:
            label = raw_label
        tail = m.group(2).strip()
    else:
        label = "Watch Charge"
        tail = s.lstrip("⚓🛡️🔑🕊").strip()
    # Always join continuation lines so wrapped commands aren't truncated.
    # Filter out separator lines (⸻ runs, ---) that belong between watches, not
    # inside the command itself.
    keep = []
    for l in content_lines:
        s = l.strip()
        if not s:
            continue
        if re.fullmatch(r"[⸻\-—]{2,}", s):
            continue
        keep.append(s)
    extra = " ".join(keep)
    command = (tail + " " + extra).strip()
    # Strip trailing separator runs that may have hitched onto the last line
    command = re.sub(r"\s*[⸻\-—]{3,}\s*$", "", command)
    command = command.strip().strip("*").strip()
    # Morning Wisdom and Evening Peace close with their own labels (Principal 2026-11-07).
    icon = "🛡️"
    if re.match(r"(?i)wis|key|word to", label):
        icon = "🔑"
    elif re.match(r"(?i)prompt for peace|peace|evening|rest", label):
        icon = "🕊️"
    return f'<div class="helm"><span class="helm-icon">{icon}</span> <span class="helm-label">{escape(label)}:</span> {escape(command)}</div>'


def render_audio_slot(date, watch_key):
    audio_dir = REPO / "docs/assets/audio/readings"
    abs_path = resolve_audio_asset(audio_dir, date, watch_key)
    if abs_path:
        rel = f"../assets/audio/readings/{abs_path.name}"
        # PJG-0809-SPD1: explicit playback-rate chips (1 / 1.25 / 1.5 / 2)
        return f"""<div class="audio-slot">
  <audio class="watch-audio" controls preload="metadata" style="width:100%;max-width:560px;">
    <source src="{rel}" type="audio/mpeg">
    Your browser does not support audio.
  </audio>
  <div class="audio-speed" role="group" aria-label="Playback speed">
    <button type="button" class="audio-speed-btn is-active" data-rate="1" aria-pressed="true">1×</button>
    <button type="button" class="audio-speed-btn" data-rate="1.25" aria-pressed="false">1.25×</button>
    <button type="button" class="audio-speed-btn" data-rate="1.5" aria-pressed="false">1.5×</button>
    <button type="button" class="audio-speed-btn" data-rate="2" aria-pressed="false">2×</button>
  </div>
  <div class="audio-cap">🎙️ Audio — {WATCH_BY_KEY[watch_key]['title']}</div>
</div>"""
    # No audio yet → render nothing (avoids a visible placeholder that TTS
    # readers like Speechify would read aloud). Re-enabled automatically once
    # the .mp3 exists for this watch.
    return ""


def render_share_button(slug, title, all_watches=False):
    """Render an accessible share control for one watch or the full day."""
    if all_watches:
        button_text = "Share all of today’s readings"
        aria_label = button_text
        wrapper_class = "share-actions share-actions-all"
    else:
        button_text = "Share this reading"
        aria_label = f"Share this reading: {title}"
        wrapper_class = "share-actions share-actions-watch"
    return (
        f'<div class="{wrapper_class}">'
        f'<button type="button" class="share-reading" '
        f'data-share-hash="{escape(slug)}" data-share-title="{escape(title)}" '
        f'aria-label="{escape(aria_label)}">'
        f'<span class="share-icon" aria-hidden="true">↗</span> {escape(button_text)}'
        f'</button>'
        f'<span class="share-status" role="status" aria-live="polite" aria-atomic="true"></span>'
        f'</div>'
    )


class CivicLinkError(Exception):
    """Raised when a civic_links entry fails validation; fails the build."""


CIVIC_LINK_TYPES = {"resolute_profile", "government_page"}
CIVIC_RESOLUTE_HOST_RE = re.compile(r"^https://usmcmin\.com/candidates/", re.IGNORECASE)
CIVIC_GOV_HOST_RE = re.compile(
    r"^https://([\w.-]+\.gov|va-fredericksburg\.civicplus\.com)(/|$)", re.IGNORECASE
)
CIVIC_REQUIRED_FIELDS = ("mention", "name", "office", "type", "url")


def parse_civic_links(content_lines, date, watch_key, mention_check_text):
    """Parse the civic_links authoring block.

    Authoring form (inside the Citizen watch only), one bullet per entry:
      🔗 Civic Links
      - mention: "the mayor of Fredericksburg" | name: Kerry Devine | office: Mayor of Fredericksburg | type: resolute_profile | url: https://usmcmin.com/candidates/va/kerry-devine.html

    Returns a list of dicts: {mention, name, office, link_type, url}.
    Raises CivicLinkError with a clear message on any violation — this is
    meant to fail the build loudly, never to degrade silently.
    """
    links = []
    for raw in content_lines:
        s = raw.strip()
        if not s or s in ("⸻", "---") or re.fullmatch(r"[⸻\-—]{2,}", s):
            continue
        if not s.startswith(("-", "*", "•")):
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links line is not a bullet entry: {s!r}"
            )
        s = s.lstrip("-*• \t")
        fields = {}
        for part in s.split("|"):
            if ":" not in part:
                raise CivicLinkError(
                    f"{date} {watch_key}: civic_links malformed field "
                    f"(expected 'key: value') in {part.strip()!r}"
                )
            k, v = part.split(":", 1)
            fields[k.strip().lower()] = v.strip().strip('"').strip("'")

        missing = [f for f in CIVIC_REQUIRED_FIELDS if not fields.get(f)]
        if missing:
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links entry missing required "
                f"field(s) {missing}: {s!r}"
            )

        link_type = fields["type"].strip()
        if link_type not in CIVIC_LINK_TYPES:
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links link_type must be exactly "
                f"'resolute_profile' or 'government_page', got {link_type!r}"
            )

        url = fields["url"].strip()
        if not url.lower().startswith("https://"):
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links url must be https, got {url!r}"
            )
        if link_type == "resolute_profile" and not CIVIC_RESOLUTE_HOST_RE.match(url):
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links resolute_profile url must start "
                f"with https://usmcmin.com/candidates/ — got {url!r}"
            )
        if link_type == "government_page" and not CIVIC_GOV_HOST_RE.match(url):
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links government_page url must be https "
                f"on an official .gov host or va-fredericksburg.civicplus.com — got {url!r}"
            )

        mention = fields["mention"].strip()
        if mention not in mention_check_text:
            raise CivicLinkError(
                f"{date} {watch_key}: civic_links mention {mention!r} does not "
                f"appear anywhere in the Citizen watch's reading text"
            )

        links.append({
            "mention": mention,
            "name": fields["name"].strip(),
            "office": fields["office"].strip(),
            "link_type": link_type,
            "url": url,
        })
    return links


CIVIC_LINKS_CSS = """<style>
.civic-links {
    background: var(--bg-card2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px 16px;
    margin-top: 16px;
}
.civic-links-title { color: var(--gold); font-weight: 600; margin-bottom: 8px; font-size: 0.92rem; }
.civic-links-list { list-style: none; padding: 0; margin: 0; }
.civic-link-item { font-size: 0.9rem; line-height: 1.5; margin-bottom: 6px; color: var(--white); }
.civic-link-item:last-child { margin-bottom: 0; }
.civic-link-name { font-weight: 600; }
.civic-link-office { color: var(--gray); }
.civic-link-item a { text-decoration: underline; padding: 2px 0; }
.civic-link-item a:focus-visible { outline: 2px solid var(--gold-light); outline-offset: 2px; }
@media (max-width: 390px) {
    .civic-links { padding: 12px 14px; }
    .civic-link-item { font-size: 0.88rem; }
}
</style>"""


def render_civic_links(links):
    """'Pray for them by name' block under the Citizen reading. No score,
    grade, or rating wording — name, office, and a plain profile/page link.

    Styles ship INLINE here (scoped <style> inside the block), never in the
    page-level CSS constant, so a day with no civic_links entries renders
    byte-identical to a day that never had the feature at all — the
    optional-feature contract (PJG-0809/POP-1203-BRIEF)."""
    if not links:
        return ""
    items = []
    for l in links:
        label = "View profile" if l["link_type"] == "resolute_profile" else "Official page"
        items.append(
            '<li class="civic-link-item">'
            f'<span class="civic-link-name">{escape(l["name"])}</span>, '
            f'<span class="civic-link-office">{escape(l["office"])}</span> — '
            f'<a href="{escape(l["url"])}" rel="noopener noreferrer" target="_blank" '
            f'aria-label="{escape(label + ": " + l["name"])}">'
            f'{escape(label)}</a>'
            '</li>'
        )
    return (
        CIVIC_LINKS_CSS +
        '<div class="civic-links">'
        '<div class="civic-links-title">🏛️ Pray for them by name</div>'
        f'<ul class="civic-links-list">{"".join(items)}</ul>'
        '</div>'
    )


def render_watch(date, watch_key, intro, body_lines):
    """Render one full watch section to HTML."""
    w = WATCH_BY_KEY[watch_key]
    pieces = [f'<section class="watch watch-{watch_key}" id="{watch_key}" data-watch="{watch_key}">']
    pieces.append(
        f'<div class="watch-header">'
        f'<span class="watch-time">{w["time"]}</span> '
        f'<h2>{escape(w["title"])}</h2>'
        f'<button type="button" class="copy-btn copy-btn-sm" data-copy-watch>'
        f'Copy This Watch</button></div>'
    )
    if intro:
        pieces.append(f'<p class="intro">{escape(intro)}</p>')

    pieces.append(render_audio_slot(date, watch_key))

    sections = parse_sections(body_lines)
    rendered_keys = set()

    for key, marker_line, content in sections:
        if key in ("scripture", "scripture_alt"):
            pieces.append(render_scripture_block(marker_line, content))
        elif key == "context":
            # detect which context-type from the marker text for label
            mt = marker_line.lower()
            if "briefing" in mt:
                label_emoji, label = "🗺️", "Briefing Summary"
            elif "field notes" in mt:
                label_emoji, label = "🗺️", "Field Notes"
            elif "situation report" in mt:
                label_emoji, label = "🛰️", "Situation Report"
            else:
                label_emoji, label = "🧭", "Context Summary"
            pieces.append(render_section(label_emoji, label, md_to_html_lines(content), "context"))
        elif key == "real_man":
            trait = extract_real_man_trait(marker_line)
            label = f"Reflection for a REAL MAN — {trait}" if trait else "Reflection for a REAL MAN"
            pieces.append(render_section("🛡️", label, md_to_html_lines(content), "reflection"))
        elif key == "happy":
            letter, virtue = extract_virtue(marker_line, "happy")
            label = f"Reflection for Your Wife — H.A.P.P.Y. Husband — {virtue}" if virtue else "Reflection for Your Wife — H.A.P.P.Y. Husband"
            pieces.append(render_section("❤️", label, md_to_html_lines(content), "reflection"))
        elif key == "fulfilled":
            letter, virtue = extract_virtue(marker_line, "fulfilled")
            label = f"Reflection for Your Children — F.U.L.F.I.L.L.E.D. Father — {virtue}" if virtue else "Reflection for Your Children — F.U.L.F.I.L.L.E.D. Father"
            pieces.append(render_section("👨‍👦", label, md_to_html_lines(content), "reflection"))
        elif key == "resolute":
            letter, virtue = extract_virtue(marker_line, "resolute")
            label = f"Reflection for a R.E.S.O.L.U.T.E. Citizen — {virtue}" if virtue else "Reflection for a R.E.S.O.L.U.T.E. Citizen"
            pieces.append(render_section("🛡️", label, md_to_html_lines(content), "reflection resolute"))
        elif key == "history":
            # try to pull "January 1" date from marker line
            m = re.search(r"American History\s*[—\-–]\s*(.+?)\s*$", marker_line)
            dlabel = m.group(1).strip() if m else ""
            label = f"This Day in American History — {dlabel}" if dlabel else "This Day in American History"
            pieces.append(render_section("🦅", label, md_to_html_lines(content), "history"))
        elif key == "evening_ref":
            pieces.append(render_section("🌾", "Reflection for a Man of God", md_to_html_lines(content), "reflection"))
        elif key == "application":
            # Render as bullet list if content has bullets, else as prose.
            # A bullet may wrap across multiple lines — only the FIRST line of each
            # bullet starts with •/-/* so subsequent unmarked lines must be merged
            # back into the previous bullet (not treated as separate prose).
            bullets = []
            leading_prose = []   # any prose BEFORE the first bullet
            trailing_prose = []  # prose AFTER the last bullet
            mode = "leading"     # "leading" -> "bullets" -> "trailing"
            for line in content:
                ls = line.strip()
                if not ls:
                    continue
                if ls.startswith(("•", "-")) and not ls.startswith(("**", "---")):
                    bullets.append(ls.lstrip("•- \t"))
                    mode = "bullets"
                elif ls.startswith("*") and not ls.startswith("**"):
                    bullets.append(ls.lstrip("* \t"))
                    mode = "bullets"
                else:
                    if mode == "bullets":
                        # Continuation of the previous bullet OR trailing prose.
                        # Heuristic: if the line looks like a sentence start (Capital
                        # letter beginning + ends a thought), treat as trailing prose;
                        # if it looks like a wrap (lowercase, or no terminal punct on
                        # the previous bullet), merge into previous bullet.
                        prev_ends_clean = bullets[-1].rstrip().endswith((".", "!", "?", ":", ";"))
                        looks_like_new_sentence = ls[:1].isupper() and prev_ends_clean
                        if looks_like_new_sentence:
                            trailing_prose.append(ls)
                            mode = "trailing"
                        else:
                            bullets[-1] = bullets[-1].rstrip() + " " + ls
                    elif mode == "trailing":
                        trailing_prose.append(ls)
                    else:
                        leading_prose.append(ls)
            # Render
            prose = leading_prose + trailing_prose
            inner = []
            if bullets:
                inner.append("<ul class='application'>")
                for b in bullets:
                    # Bold any leading **label**
                    bh = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escape(b).replace("&amp;lt;", "<").replace("&amp;gt;", ">"))
                    inner.append(f"<li>{bh}</li>")
                inner.append("</ul>")
            if prose:
                p = "<br>".join(escape(p) for p in prose)
                p = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", p)
                inner.append(f"<p class='application-prose'>{p}</p>")
            pieces.append(render_section("⛏️", "Personal Application", "\n".join(inner), "application-block"))
        elif key in ("prayer", "prayer_alt"):
            # Determine prayer subtitle (might be "Prayer from the Stateroom", etc.)
            m = re.search(r"(Prayer(?:\s+from\s+the\s+\w+)?)", marker_line, re.IGNORECASE)
            title = m.group(1) if m else w["prayer_default"]
            pieces.append(render_prayer(content, title=title))
        elif key == "helm":
            pieces.append(render_helm(marker_line, content))
        elif key == "civic_links":
            if watch_key != "citizen":
                raise CivicLinkError(
                    f"{date} {watch_key}: civic_links is only valid inside the "
                    f"Citizen (third) watch"
                )
            mention_check_text = (intro or "") + "\n" + "\n".join(body_lines)
            links = parse_civic_links(content, date, watch_key, mention_check_text)
            pieces.append(render_civic_links(links))
        rendered_keys.add(key)

    pieces.append(render_share_button(watch_key, w["title"]))
    pieces.append('</section>')
    return "\n".join(pieces)


# ────────────────────────────────────────────────────────────────────────
# PAGE-LEVEL RENDER
# ────────────────────────────────────────────────────────────────────────

CSS = """
* { margin: 0; padding: 0; box-sizing: border-box; }
:root {
    --bg-dark: #000000; --bg-card: #111111; --bg-card2: #161616;
    --gold: #D4AF37; --gold-light: #F4D470;
    --white: #FFFFFF; --gray: #888888; --border: #333333;
}
body {
    font-family: 'Inter', sans-serif;
    background-color: var(--bg-dark);
    color: var(--white);
    min-height: 100vh;
    line-height: 1.7;
}
h1, h2, h3 { font-family: 'Playfair Display', serif; font-weight: 700; }
.container { max-width: 820px; margin: 0 auto; padding: 24px 20px 60px; }
a { color: var(--gold); text-decoration: none; }
a:hover { color: var(--gold-light); text-decoration: underline; }

.nav-back { margin-bottom: 14px; font-size: 0.95rem; }

.hero { text-align: center; padding: 16px 0 10px; border-bottom: 1px solid var(--border); margin-bottom: 18px; }
.hero h1 { font-size: clamp(1.5rem, 4vw, 2.2rem); color: var(--white); margin-bottom: 6px; }
.hero .subtitle { color: var(--gold); font-size: 0.95rem; font-style: italic; }
.hero .doc-line { color: var(--gray); font-size: 0.82rem; margin-top: 6px; }

.watch-tabs {
    position: sticky; top: 0; z-index: 30;
    background: var(--bg-dark);
    border-bottom: 1px solid var(--border);
    display: flex; flex-wrap: wrap; gap: 6px;
    padding: 12px 0 14px;
    margin-bottom: 18px;
}
.watch-tab {
    flex: 1 1 90px;
    text-align: center;
    padding: 8px 6px;
    border: 1px solid var(--border);
    border-radius: 100px;
    background: var(--bg-card);
    color: var(--gray);
    font-size: 0.85rem; font-weight: 500;
    transition: all 0.15s ease;
    text-decoration: none !important;
    white-space: nowrap;
}
.watch-tab:hover { color: var(--white); border-color: var(--gold); text-decoration: none !important; }
.watch-tab.active { background: var(--gold); color: #000; border-color: var(--gold); font-weight: 600; }
.watch-tab .tab-time { display: block; font-size: 0.7rem; opacity: 0.7; font-family: monospace; }
.watch-tab.active .tab-time { opacity: 1; }

/* "NOW" badge — shown on the watch tab whose time window contains current local time */
.watch-tab.is-now { position: relative; box-shadow: 0 0 0 1px var(--gold-light) inset; }
.watch-tab.is-now::after {
  content: "NOW";
  position: absolute; top: -7px; right: -4px;
  background: var(--gold-light); color: #000;
  font-size: 0.55rem; font-weight: 700;
  padding: 1px 5px; border-radius: 100px;
  letter-spacing: 0.08em;
}

.watch {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 24px 22px;
    margin-bottom: 22px;
    scroll-margin-top: 80px;
}
.watch-header { display: flex; align-items: baseline; gap: 14px; margin-bottom: 10px; flex-wrap: wrap; }
.watch-time {
    background: var(--bg-card2); color: var(--gold);
    padding: 4px 12px; border-radius: 100px;
    font-family: 'Inter', monospace; font-size: 0.85rem; font-weight: 600;
    letter-spacing: 0.05em;
}
.watch-header h2 { font-size: 1.35rem; color: var(--white); }

.intro { color: var(--gray); font-style: italic; margin-bottom: 14px; }

.audio-slot {
    margin: 14px 0 18px;
    padding: 12px 14px;
    background: var(--bg-card2);
    border-radius: 8px;
    border: 1px dashed var(--border);
}
.audio-slot.audio-pending { opacity: 0.55; }
.audio-cap { font-size: 0.8rem; color: var(--gray); margin-top: 6px; }
.audio-speed {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 10px;
    align-items: center;
}
.audio-speed-btn {
    min-width: 48px;
    min-height: 40px;
    padding: 8px 12px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--bg-card);
    color: var(--gray);
    font-family: 'Inter', system-ui, sans-serif;
    font-size: 0.85rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
    touch-action: manipulation;
}
.audio-speed-btn:hover,
.audio-speed-btn:focus-visible {
    border-color: var(--gold);
    color: var(--white);
    outline: none;
}
.audio-speed-btn.is-active {
    background: linear-gradient(135deg, var(--gold), var(--gold-light, #d4af37));
    border-color: var(--gold);
    color: #111;
}

.scripture {
    background: var(--bg-card2);
    border-left: 3px solid var(--gold);
    border-radius: 6px;
    padding: 16px 20px;
    margin: 16px 0 22px;
}
.scripture-ref { font-weight: 600; color: var(--gold); margin-bottom: 12px; font-size: 0.95rem; }
.scripture-text p { margin-bottom: 8px; }
.scripture-text p.stanza { margin-bottom: 14px; }

.section-label {
    font-family: 'Playfair Display', serif;
    color: var(--gold); font-weight: 700; font-size: 1.05rem;
    margin: 22px 0 10px; padding-top: 10px; border-top: 1px solid var(--border);
}
.section p, .context p, .reflection p, .history p, .application-block p { margin-bottom: 12px; }

ul.application { padding-left: 22px; margin: 8px 0 14px; }
ul.application li { margin-bottom: 8px; }
.application-prose { font-style: italic; color: var(--gold-light); margin-top: 12px; }

.history ul { padding-left: 22px; margin: 8px 0; }
.history li { margin-bottom: 6px; }
.history { overflow: hidden; } /* a ⸻ separator run is wider than a phone; clip it to the card */

.prayer {
    background: var(--bg-card2);
    border-left: 3px solid var(--gold-light);
    border-radius: 6px;
    padding: 16px 20px;
    margin: 22px 0;
}
.prayer-title { color: var(--gold-light); font-weight: 600; margin-bottom: 10px; font-size: 0.95rem; }
.prayer p { line-height: 1.85; margin-bottom: 8px; }

.helm {
    background: var(--bg-card2);
    border-radius: 6px;
    padding: 12px 18px;
    margin-top: 14px;
    font-size: 0.95rem;
}
.helm-icon { color: var(--gold); font-size: 1.1rem; }
.helm-label { color: var(--gold); font-weight: 600; }

.share-actions { display: flex; justify-content: center; }
.share-actions-all[hidden] { display: none; }
.share-actions-all { margin: -4px 0 18px; }
.share-actions-watch {
    margin-top: 22px;
    padding-top: 18px;
    border-top: 1px solid var(--border);
}
.share-reading {
    appearance: none;
    border: 1px solid var(--gold);
    border-radius: 8px;
    background: transparent;
    color: var(--gold-light);
    cursor: pointer;
    font: 600 0.92rem/1.2 'Inter', sans-serif;
    padding: 11px 18px;
    transition: background 0.15s ease, color 0.15s ease, transform 0.15s ease;
}
.share-reading:hover,
.share-reading:focus-visible {
    background: var(--gold);
    color: #000;
    outline: none;
}
.share-reading:active { transform: translateY(1px); }
.share-reading.share-success { background: #244b32; border-color: #73c98b; color: #fff; }
.share-reading.share-error { border-color: #d36b6b; color: #ffb3b3; }
.share-icon { font-size: 1.05em; margin-right: 3px; }
.share-status {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
    border: 0;
}

footer {
    text-align: center;
    color: var(--gray);
    font-size: 0.82rem;
    margin-top: 32px;
    padding-top: 18px;
    border-top: 1px solid var(--border);
}
footer .draft-tag {
    display: inline-block;
    background: #2a2410;
    color: var(--gold);
    padding: 4px 12px;
    border-radius: 100px;
    font-size: 0.78rem;
    margin-bottom: 6px;
    letter-spacing: 0.05em;
}
footer .draft-note {
    color: var(--gray);
    font-size: 0.78rem;
    margin: 0 0 8px;
    line-height: 1.35;
}


/* PJG-0024 — Month Ahead / Month in Review (day-boundary only; bare/#all) */
.month-brief {
  background: var(--bg-card);
  border: 1px solid var(--gold);
  border-radius: 14px;
  padding: 18px 20px 16px;
  margin: 0 0 20px;
  scroll-margin-top: 80px;
}
.month-brief.month-review { margin-top: 8px; margin-bottom: 28px; }
.month-brief-kicker {
  color: var(--gold);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  margin-bottom: 6px;
}
.month-brief h2 {
  font-size: 1.35rem;
  color: var(--white);
  margin-bottom: 8px;
  line-height: 1.15;
}
.month-brief .month-lede {
  color: var(--gray);
  font-size: 0.95rem;
  line-height: 1.45;
  margin-bottom: 12px;
}
.month-brief .month-lede strong { color: var(--gold-light); }
.month-brief .month-bookends {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin: 10px 0 12px;
}
@media (max-width: 640px) {
  .month-brief .month-bookends { grid-template-columns: 1fr; }
}
.month-brief .bookend {
  background: var(--bg-card2);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 12px;
}
.month-brief .bookend b {
  display: block;
  color: var(--gold);
  font-size: 0.72rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin-bottom: 4px;
}
.month-brief .bookend .when { color: var(--white); font-size: 0.86rem; font-weight: 600; line-height: 1.3; }
.month-brief .chips { margin: 8px 0 10px; }
.month-brief .chip {
  display: inline-block;
  border: 1px solid var(--border);
  background: #0d0d0d;
  color: var(--gold-light);
  padding: 2px 8px;
  margin: 0 4px 4px 0;
  border-radius: 100px;
  font-size: 0.72rem;
  font-weight: 600;
}
.month-brief .beats { margin: 6px 0 10px 18px; color: var(--white); }
.month-brief .beats li { margin-bottom: 6px; font-size: 0.9rem; line-height: 1.35; }
.month-brief .charge {
  background: #0a0a0a;
  border-top: 2px solid var(--gold);
  border-radius: 0 0 10px 10px;
  padding: 12px 14px;
  margin-top: 8px;
}
.month-brief .charge .label {
  color: var(--gold);
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}
.month-brief .charge p { color: var(--white); margin-top: 6px; font-size: 0.92rem; line-height: 1.4; }
.month-brief a.month-print {
  color: var(--gold-light);
  text-decoration: underline;
  font-weight: 600;
}
.month-brief a.month-print:hover { color: var(--white); }
.month-brief .month-foot {
  margin-top: 10px;
  font-size: 0.75rem;
  color: var(--gray);
}

/* PJG-0012 — Copy Full Day / Copy This Watch (plain text for Speechify paste) */
.copy-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
  margin: -6px 0 14px;
}
.copy-btn {
  appearance: none;
  -webkit-appearance: none;
  min-height: 44px;
  padding: 10px 16px;
  border: 1px solid var(--gold);
  border-radius: 100px;
  background: transparent;
  color: var(--gold);
  font-family: 'Inter', sans-serif;
  font-size: 0.9rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}
.copy-btn:hover, .copy-btn:focus-visible {
  background: var(--gold);
  color: #000;
  outline: none;
}
.copy-btn-sm {
  min-height: 40px;
  padding: 8px 12px;
  font-size: 0.8rem;
  margin-left: auto;
}
.copy-hint {
  color: var(--gray);
  font-size: 0.8rem;
  flex: 1 1 220px;
}
.copy-toast {
  position: fixed;
  left: 50%;
  bottom: 24px;
  transform: translateX(-50%) translateY(12px);
  background: var(--gold);
  color: #000;
  font-weight: 700;
  font-size: 0.9rem;
  padding: 10px 18px;
  border-radius: 100px;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.18s ease, transform 0.18s ease;
  z-index: 100;
  box-shadow: 0 8px 24px rgba(0,0,0,0.45);
}
.copy-toast.show {
  opacity: 1;
  transform: translateX(-50%) translateY(0);
}
@media (max-width: 540px) {
    .watch-tab { flex: 1 1 64px; font-size: 0.78rem; padding: 6px 4px; }
    .watch-tab .tab-time { font-size: 0.65rem; }
    .share-reading { width: 100%; }
    .copy-btn { width: 100%; }
    .copy-btn-sm { width: auto; margin-left: 0; }
    .watch-header { gap: 10px; }
}
"""

TAB_JS = """
(function(){
  const SLUGS = ['all','wisdom','husband','father','citizen','peace'];

  // Watch windows in local hours (each watch is "live" from its start time
  // until the NEXT watch begins). Evening peace owns 21:00 → 04:59.
  function currentWatchSlug() {
    const h = new Date().getHours();
    if (h >= 5  && h < 7)  return 'wisdom';
    if (h >= 7  && h < 11) return 'husband';
    if (h >= 11 && h < 15) return 'father';
    if (h >= 15 && h < 21) return 'citizen';
    return 'peace';                       // 21:00 – 04:59
  }
  const NOW_SLUG = currentWatchSlug();

  function markNowBadge(){
    document.querySelectorAll('.watch-tab').forEach(t => {
      t.classList.toggle('is-now', t.dataset.tab === NOW_SLUG);
    });
  }
  // PJG-0014: canonical short slugs + legacy aliases
  const ALIASES = {
    'watch-wisdom': 'wisdom',
    'watch-husband': 'husband',
    'watch-father': 'father',
    'watch-citizen': 'citizen',
    'watch-peace': 'peace',
    'first': 'husband',
    'second': 'father',
    'third': 'citizen',
  };
  function normalizeSlug(raw) {
    const s = (raw || '').replace(/^#/, '').trim().toLowerCase();
    if (!s) return 'all';
    if (SLUGS.includes(s)) return s;
    if (ALIASES[s]) return ALIASES[s];
    return 'all'; // unknown → all (safe; keeps bare/Speechify path)
  }
  function showOnly(slug){
    slug = normalizeSlug(slug);
    const isAll = slug === 'all';
    document.querySelectorAll('section.watch').forEach(s => {
      s.style.display = (isAll || s.dataset.watch === slug) ? '' : 'none';
    });
    // PJG-0024: month Ahead/Review live outside watches; bare/#all only
    document.querySelectorAll('.month-brief').forEach(el => {
      el.style.display = isAll ? '' : 'none';
    });
    document.querySelectorAll('.watch-tab').forEach(t => {
      t.classList.toggle('active', t.dataset.tab === (isAll ? 'all' : slug));
    });
    const allShare = document.querySelector('.share-actions-all');
    if (allShare) allShare.hidden = !isAll;
  }
  function applyHash(raw, {scroll=false} = {}) {
    const hadHash = !!(raw && String(raw).replace(/^#/, '').trim());
    const slug = normalizeSlug(raw);
    // Canonicalize only when a hash is present (never force #all onto bare URLs — PJG-0012)
    if (hadHash) {
      const canon = '#' + slug;
      if (location.hash.toLowerCase() !== canon) history.replaceState(null, '', canon);
    }
    showOnly(slug);
    if (scroll) {
      if (slug !== 'all') {
        document.getElementById(slug)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    }
  }
  document.querySelectorAll('.watch-tab').forEach(t => {
    t.addEventListener('click', function(e){
      e.preventDefault();
      const slug = normalizeSlug(this.dataset.tab);
      history.replaceState(null, '', '#' + slug);
      showOnly(slug);
      if (slug === 'all') window.scrollTo({top: 0, behavior:'smooth'});
      else document.getElementById(slug)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });
  window.addEventListener('hashchange', () => applyHash(location.hash, {scroll: true}));

  async function copyShareLink(url) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(url);
      return;
    }
    const textArea = document.createElement('textarea');
    textArea.value = url;
    textArea.setAttribute('readonly', '');
    textArea.style.position = 'fixed';
    textArea.style.opacity = '0';
    document.body.appendChild(textArea);
    textArea.select();
    textArea.setSelectionRange(0, textArea.value.length);
    const copied = document.execCommand('copy');
    textArea.remove();
    if (!copied) throw new Error('Copy command failed');
  }

  function showShareStatus(button, text, className) {
    const original = button.dataset.originalLabel || button.innerHTML;
    button.dataset.originalLabel = original;
    button.textContent = text;
    button.classList.remove('share-success', 'share-error');
    button.classList.add(className);
    const status = button.parentElement.querySelector('.share-status');
    if (status) {
      if (status.textContent === text) {
        status.textContent = '';
        window.setTimeout(() => { status.textContent = text; }, 50);
      } else {
        status.textContent = text;
      }
    }
    window.setTimeout(() => {
      button.innerHTML = original;
      button.classList.remove('share-success', 'share-error');
    }, 2200);
  }

  document.querySelectorAll('.share-reading').forEach(button => {
    button.addEventListener('click', async function(){
      const slug = this.dataset.shareHash;
      const watchTitle = this.dataset.shareTitle;
      const shareUrl = new URL(window.location.href);
      shareUrl.search = '';
      shareUrl.hash = '#' + slug;
      const isAll = slug === 'all';
      const dateLabel = document.querySelector('.hero h1').textContent.trim();
      const title = isAll ? `${dateLabel} — All Today’s Readings` : watchTitle;
      const text = isAll
        ? `All five Uniting, Serving, Mentoring and Counseling Ministries readings for ${dateLabel}`
        : `${watchTitle} — Uniting, Serving, Mentoring and Counseling Ministries`;
      try {
        if (navigator.share) {
          await navigator.share({title, text, url: shareUrl.toString()});
          showShareStatus(this, '✓ Shared', 'share-success');
        } else {
          await copyShareLink(shareUrl.toString());
          showShareStatus(this, '✓ Link copied', 'share-success');
        }
      } catch (error) {
        if (error && error.name === 'AbortError') return;
        try {
          await copyShareLink(shareUrl.toString());
          showShareStatus(this, '✓ Link copied', 'share-success');
        } catch (_copyError) {
          showShareStatus(this, 'Unable to share', 'share-error');
        }
      }
    });
  });

  // Initial selection (PJG-0012 + PJG-0014):
  //   bare URL → all five (Speechify / Copy Full Day)
  //   #wisdom etc → single watch; legacy #watch-wisdom aliased
  //   NOW badge remains visual-only
  markNowBadge();
  if (location.hash) {
    const slug = normalizeSlug(location.hash);
    const canon = '#' + slug;
    if (location.hash.toLowerCase() !== canon) history.replaceState(null, '', canon);
    showOnly(slug);
  } else {
    showOnly('all');
  }
  // PJG-0012 — plain-text copy for Speechify paste
  function copyToast(msg){
    let el = document.getElementById('copy-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'copy-toast';
      el.className = 'copy-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(el._hideTimer);
    el._hideTimer = setTimeout(() => el.classList.remove('show'), 2000);
  }
  function fallbackCopyText(text){
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-9999px';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }
  async function copyPlainText(text, okMsg){
    const cleaned = (text || '').replace(/\\n{3,}/g, '\\n\\n').trim() + '\\n';
    let ok = false;
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(cleaned);
        ok = true;
      } catch (e) {
        ok = fallbackCopyText(cleaned);
      }
    } else {
      ok = fallbackCopyText(cleaned);
    }
    copyToast(ok ? okMsg : 'Copy failed — long-press to select text');
  }
  function watchPlainText(section){
    if (!section) return '';
    const time = (section.querySelector('.watch-time')?.textContent || '').trim();
    const title = (section.querySelector('.watch-header h2')?.textContent || '').trim();
    const passage = (section.querySelector('.scripture-ref')?.textContent || '')
      .replace(/^📖\\s*/, '').trim();
    const head = time && title
      ? `=== ${time} ${title}${passage ? ' — ' + passage : ''} ===`
      : `=== ${title || 'Watch'} ===`;
    const blocks = [];
    const intro = section.querySelector(':scope > .intro');
    if (intro) {
      const t = intro.innerText.trim();
      if (t) blocks.push(t);
    }
    section.querySelectorAll(':scope > .scripture').forEach(sc => {
      const ref = (sc.querySelector('.scripture-ref')?.innerText || '')
        .replace(/^📖\\s*/, '').trim();
      const body = (sc.querySelector('.scripture-text')?.innerText || '').trim();
      if (ref || body) {
        blocks.push(['Scripture' + (ref ? ' — ' + ref : ''), body].filter(Boolean).join('\\n'));
      }
    });
    section.querySelectorAll(':scope > .section').forEach(sec => {
      const label = (sec.querySelector('.section-label')?.innerText || '').trim();
      const clone = sec.cloneNode(true);
      const lab = clone.querySelector('.section-label');
      if (lab) lab.remove();
      clone.querySelectorAll('.copy-btn, .share-reading, .share-actions, .share-status').forEach(b => b.remove());
      const body = clone.innerText.replace(/\\n{3,}/g, '\\n\\n').trim();
      if (label && body) blocks.push(label + '\\n' + body);
      else if (body) blocks.push(body);
    });
    section.querySelectorAll(':scope > .prayer').forEach(pr => {
      const titleEl = pr.querySelector('.prayer-title');
      const ptitle = (titleEl?.innerText || 'Prayer').replace(/^🙏\\s*/, '').trim();
      const clone = pr.cloneNode(true);
      const t = clone.querySelector('.prayer-title');
      if (t) t.remove();
      clone.querySelectorAll('.copy-btn, .share-reading, .share-actions, .share-status').forEach(b => b.remove());
      const body = clone.innerText.replace(/\\n{3,}/g, '\\n\\n').trim();
      if (body) blocks.push(ptitle + '\\n' + body);
    });
    section.querySelectorAll(':scope > .helm').forEach(h => {
      const t = h.innerText.replace(/\\s+/g, ' ').trim();
      if (t) blocks.push(t.replace(/^🛡️\\s*/, '').replace(/^⚓\\s*/, ''));
    });
    return [head, '', ...blocks].join('\\n').trim();
  }
  function fullDayPlainText(){
    const parts = [];
    document.querySelectorAll('section.watch').forEach(s => {
      const t = watchPlainText(s);
      if (t) parts.push(t);
    });
    return parts.join('\\n\\n---\\n\\n');
  }
  document.querySelectorAll('[data-copy-full-day]').forEach(btn => {
    btn.addEventListener('click', function(){
      copyPlainText(fullDayPlainText(), 'Copied full day');
    });
  });
  document.querySelectorAll('[data-copy-watch]').forEach(btn => {
    btn.addEventListener('click', function(){
      const section = this.closest('section.watch');
      const title = (section?.querySelector('.watch-header h2')?.textContent || 'watch').trim();
      copyPlainText(watchPlainText(section), 'Copied ' + title);
    });
  });

  // PJG-0809-SPD1 — explicit playback speed chips (1 / 1.25 / 1.5 / 2)
  const SPEED_KEY = 'moop-readings-playback-rate';
  const SPEED_RATES = [1, 1.25, 1.5, 2];
  function normalizeRate(v) {
    const n = parseFloat(v);
    if (!Number.isFinite(n)) return 1;
    let best = 1, bestD = Infinity;
    for (const r of SPEED_RATES) {
      const d = Math.abs(r - n);
      if (d < bestD) { best = r; bestD = d; }
    }
    return best;
  }
  function readSavedRate() {
    try { return normalizeRate(localStorage.getItem(SPEED_KEY) || '1'); }
    catch (_) { return 1; }
  }
  function writeSavedRate(rate) {
    try { localStorage.setItem(SPEED_KEY, String(rate)); } catch (_) {}
  }
  function applyRateToSlot(slot, rate) {
    const audio = slot.querySelector('audio.watch-audio, audio');
    if (audio) {
      try { audio.playbackRate = rate; } catch (_) {}
      const reassert = () => { try { if (Math.abs(audio.playbackRate - rate) > 0.01) audio.playbackRate = rate; } catch (_) {} };
      audio.addEventListener('loadedmetadata', reassert, { once: true });
      audio.addEventListener('play', reassert);
    }
    slot.querySelectorAll('.audio-speed-btn').forEach(btn => {
      const br = normalizeRate(btn.getAttribute('data-rate'));
      const on = Math.abs(br - rate) < 0.001;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  function applyRateAll(rate) {
    document.querySelectorAll('.audio-slot').forEach(slot => applyRateToSlot(slot, rate));
  }
  let currentRate = readSavedRate();
  applyRateAll(currentRate);
  document.querySelectorAll('.audio-speed').forEach(group => {
    group.addEventListener('click', function(ev){
      const btn = ev.target.closest('.audio-speed-btn');
      if (!btn || !group.contains(btn)) return;
      ev.preventDefault();
      currentRate = normalizeRate(btn.getAttribute('data-rate'));
      writeSavedRate(currentRate);
      applyRateAll(currentRate);
    });
  });

})();
"""


def render_tabs():
    tabs = [('all', 'All Watches', '')]
    for w in WATCHES:
        short = w["title"].split("—")[0].strip()  # "Morning Wisdom", "First Watch", etc.
        # Trim "First/Second/Third Watch" labels to one-word tab labels for compactness
        short_map = {"First Watch": "Husband", "Second Watch": "Father", "Third Watch": "Citizen"}
        label = short_map.get(short, short)
        tabs.append((w["key"], label, w["time"]))
    out = ['<nav class="watch-tabs" role="tablist">']
    for slug, label, time in tabs:
        active = ' active' if slug == 'all' else ''
        time_html = f'<span class="tab-time">{time}</span> ' if time else ''
        out.append(f'<a href="#{slug}" class="watch-tab{active}" data-tab="{slug}" role="tab">{time_html}<span class="tab-label">{escape(label)}</span></a>')
    out.append('</nav>')
    return "\n".join(out)



# PJG-0010 two-tier reading version stamps (retire MOPRA Vision One)
_STAMP_COMMENT_RE = re.compile(r"<!--\s*stamp:\s*(.*?)\s*-->", re.I | re.S)
_VERSION_COMMENT_RE = re.compile(r"<!--\s*version:\s*(\{.*?\})\s*-->", re.I | re.S)


def parse_reading_version(md_text: str) -> dict:
    """Parse day-level version stamp from markdown HTML comments.

    Supported:
      <!-- version: {"label":"MOOP v1.0", ...} -->
      <!-- stamp: MOOP v1.0 · reviewed_at: 2026-07-22 21:13 EDT · PJG-0010 -->
      <!-- stamp: Original Draft Prototype · PJG-0010 -->

    Default (no Principal feedback marker): Original Draft Prototype.
    Legacy MOPRA Vision One is treated as unreviewed prototype (mis-transcription).
    """
    import json as _json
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
            data = _json.loads(vm.group(1))
            if isinstance(data, dict) and data.get("label"):
                out = dict(default)
                out.update({k: v for k, v in data.items() if v is not None})
                # never re-emit retired label
                if str(out.get("label", "")).strip() == "MOPRA Vision One":
                    return dict(default)
                return out
        except Exception:
            pass

    sm = _STAMP_COMMENT_RE.search(md_text)
    if not sm:
        return dict(default)

    raw = " ".join(sm.group(1).split())
    low = raw.lower()
    # retired mis-hear
    if "mopra vision one" in low:
        return dict(default)

    # MOOP vN.N with optional reviewed_at
    m_ver = re.search(r"MOOP\s+v\s*(\d+(?:\.\d+)?)", raw, re.I)
    if m_ver:
        ver = m_ver.group(1)
        label = f"MOOP v{ver}"
        m_at = re.search(r"reviewed_at:\s*([^·\n]+)", raw, re.I)
        reviewed_at_human = m_at.group(1).strip() if m_at else None
        # also accept "Reviewed and revised by Adam on ..."
        m_note = re.search(r"(Reviewed and revised by Adam on [^·\n]+)", raw, re.I)
        if m_note:
            note = m_note.group(1).strip()
        elif reviewed_at_human:
            note = f"Reviewed and revised by Adam on {reviewed_at_human}"
        else:
            note = "Reviewed and revised by Adam"
        status = "moop_v1" if ver.startswith("1") else f"moop_v{ver.replace('.', '_')}"
        out = {
            "label": label,
            "status": status,
            "reviewed_by": "Adam",
            "note": note,
        }
        if reviewed_at_human:
            out["reviewed_at_display"] = reviewed_at_human
        return out

    if "original draft prototype" in low or raw.strip().lower().startswith("prototype"):
        return dict(default)

    # unknown explicit stamp — still never emit MOPRA; fall back to prototype
    return dict(default)



# -- PJG-0024 month boundary briefs -------------------------------------------------
_MONTH_BRIEFS = None

def load_month_briefs():
    global _MONTH_BRIEFS
    if _MONTH_BRIEFS is not None:
        return _MONTH_BRIEFS
    path = REPO / "docs" / "assets" / "month-briefs-2026.json"
    if not path.exists():
        _MONTH_BRIEFS = {}
        return _MONTH_BRIEFS
    try:
        data = json.loads(path.read_text())
        _MONTH_BRIEFS = data.get("months") or {}
    except Exception:
        _MONTH_BRIEFS = {}
    return _MONTH_BRIEFS


def _fmt_passages(p):
    if not isinstance(p, dict):
        return ""
    w = p.get("wisdom") or ""
    n = "; ".join(x for x in [p.get("first") or "", p.get("second") or "", p.get("third") or ""] if x)
    pe = p.get("peace") or ""
    bits = []
    if w:
        bits.append("Wisdom " + w)
    if n:
        bits.append("Narrative " + n)
    if pe:
        bits.append("Peace " + pe)
    return " · ".join(bits)


def render_month_brief(date_str, kind):
    """kind: 'ahead' (day 1) or 'review' (last day). Empty string if not a boundary day."""
    try:
        dt = datetime.fromisoformat(date_str)
    except Exception:
        return ""
    briefs = load_month_briefs()
    key = f"{dt.month:02d}"
    meta = briefs.get(key)
    if not meta:
        return ""
    if kind == "ahead" and date_str != meta.get("first_date"):
        return ""
    if kind == "review" and date_str != meta.get("last_date"):
        return ""
    block = meta.get(kind) or {}
    title = escape(block.get("title") or (str(meta.get("name", "")) + " · Month"))
    lede = escape(block.get("lede") or "")
    charge = escape(block.get("charge") or "")
    kicker = "Month Ahead" if kind == "ahead" else "Month in Review"
    role = "orientation before the five watches" if kind == "ahead" else "recap after the five watches"
    open_when = escape(_fmt_passages(meta.get("open_passages") or {}))
    close_when = escape(_fmt_passages(meta.get("close_passages") or {}))
    chips = meta.get("chips") or []
    beats = meta.get("beats") or []
    chips_html = "".join(f'<span class="chip">{escape(c)}</span>' for c in chips[:10])
    beats_html = "".join(f"<li>{escape(b)}</li>" for b in beats[:5])
    chips_block = f'<div class="chips">{chips_html}</div>' if chips_html else ""
    beats_block = f'<ul class="beats">{beats_html}</ul>' if beats_html else ""
    cls = "month-brief month-ahead" if kind == "ahead" else "month-brief month-review"
    bid = "month-ahead" if kind == "ahead" else "month-review"
    return (
        f'<aside class="{cls}" id="{bid}" data-month-brief="{kind}" aria-label="{escape(kicker)}">'
        f'<div class="month-brief-kicker">{escape(kicker)} · {escape(role)}</div>'
        f'<h2>{title}</h2>'
        f'<p class="month-lede">{lede}</p>'
        f'<div class="month-bookends">'
        f'<div class="bookend"><b>Opens · {escape(meta.get("first_date", ""))}</b><div class="when">{open_when}</div></div>'
        f'<div class="bookend"><b>Closes · {escape(meta.get("last_date", ""))}</b><div class="when">{close_when}</div></div>'
        f'</div>'
        f'{chips_block}'
        f'{beats_block}'
        f'<div class="charge"><div class="label">Watch Charge</div><p>{charge}</p></div>'
        f'<div class="month-foot">Visible on bare URL / All Watches only · hidden on single-watch deep links · PJG-0024<br><a class="month-print" href="/assets/downloads/2026-Watchmans-Year-MONTH-BRIEFS-RevB.pdf">Print companion · Watchman’s Year Month Briefs (Rev B)</a></div>'
        f'</aside>'
    )


def footer_stamp_html(version: dict) -> str:
    label = escape(str(version.get("label") or "Original Draft Prototype"))
    note = version.get("note") or ""
    note_html = f'\n<div class="draft-note">{escape(str(note))}</div>' if note else ""
    return f'<div class="draft-tag">{label}</div>{note_html}'


def doc_line_for(dt):
    return "MOOP's 2026 Daily Bible Readings"


def render_page(date_str, md_text, version=None):
    dt = datetime.fromisoformat(date_str)
    day_of_year = dt.timetuple().tm_yday
    date_label = dt.strftime("%A, %B ") + str(dt.day) + dt.strftime(", %Y")

    watches = split_into_watches(md_text)
    if not watches:
        print(f"  ⚠ no watches detected in {date_str}.md")
        return None

    watches_html = "\n\n".join(render_watch(date_str, key, intro, body) for key, intro, body in watches)
    tabs_html = render_tabs()

    title = escape(date_label) + " — Daily Reading | Uniting, Serving, Mentoring & Counseling Ministries"
    doc_line = doc_line_for(dt)
    # PJG-0010: two-tier stamp (Prototype vs MOOP vN). version passed in or default prototype.
    version = version or {
        "label": "Original Draft Prototype",
        "status": "prototype",
        "note": "To be reviewed by MOOP and updated",
    }
    stamp_footer = footer_stamp_html(version)
    month_ahead_html = render_month_brief(date_str, "ahead")
    month_review_html = render_month_brief(date_str, "review")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<link rel="icon" type="image/svg+xml" href="/assets/icons/favicon.svg">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<div class="container">

<div class="nav-back">← <a href="/chronological.html">The Watchman's Chronological Plan</a></div>

<div class="hero">
<h1>{escape(date_label)}</h1>
<div class="subtitle">Daily Reading — Day {day_of_year} of 365</div>
<div class="doc-line">{escape(doc_line)}</div>
</div>

{tabs_html}

<div class="copy-bar">
<button type="button" class="copy-btn" data-copy-full-day>Copy Full Day</button>
<span class="copy-hint">Speechify / full-day link: use this page as-is (All Watches) or Copy Full Day.</span>
</div>
<div id="copy-toast" class="copy-toast" role="status" aria-live="polite"></div>

{render_share_button('all', "All Today’s Readings", all_watches=True)}

{month_ahead_html}

{watches_html}

{month_review_html}

<footer>
{stamp_footer}
<div>Uniting, Serving, Mentoring and Counseling Ministries · The Watchman's Chronological Plan for the Year of our Lord 2026</div>
<div style="margin-top:6px;font-size:0.78rem;">Adam Johns &middot; rich interpretive blend &middot; divine name LORD</div>
</footer>

</div>
<script>{TAB_JS}</script>
<script src="/assets/js/read-scroll.js?v=20261124a" defer></script>
<script src="/assets/js/site-nav.js?v=20261004" defer></script>
</body>
</html>
"""
    return html


def write_inventory():
    """Scan docs/readings/*.html and write docs/assets/readings-available.json
    so chronological.html can gate the 'Open Full Reading' link."""
    import json
    dates = sorted(
        f.stem for f in OUT_DIR.glob("*.html")
        if re.match(r"^\d{4}-\d{2}-\d{2}\.html$", f.name)
    )
    inv = {
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "count": len(dates),
        "dates": dates,
    }
    inv_path = REPO / "docs" / "assets" / "readings-available.json"
    inv_path.parent.mkdir(parents=True, exist_ok=True)
    inv_path.write_text(json.dumps(inv, indent=2))
    print(f"Inventory: {len(dates)} dates -> {inv_path}")


def build_one(date_str):
    src = DATA_DIR / f"{date_str}.md"
    if not src.exists():
        print(f"  ⚠ missing: {src}")
        return False
    md_text = src.read_text()
    # Keep HTML comments for stamp detection, but do not render them into watch bodies
    stamp_src = md_text
    version = parse_reading_version(stamp_src)
    md_body = re.sub(r"<!--.*?-->", "", md_text, flags=re.S)
    html = render_page(date_str, md_body, version=version)
    if html is None:
        return False
    validate_audio_render(
        REPO / "docs/assets/audio/readings",
        date_str,
        ["wisdom", "first", "second", "third", "peace"],
        html,
    )
    out = OUT_DIR / f"{date_str}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    kb = out.stat().st_size / 1024
    print(f"  ✓ {date_str}  ({kb:.1f} KB)")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", help="single date like 2026-01-01")
    ap.add_argument("--all", action="store_true", help="render every .md in data/readings/")
    ap.add_argument("--date-range", nargs=2, metavar=("START", "END"), help="render range inclusive")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.all:
        files = sorted(DATA_DIR.glob("*.md"))
        # Skip the canonical reference variants (they're not actual day files)
        files = [f for f in files if re.match(r"^\d{4}-\d{2}-\d{2}\.md$", f.name)]
        print(f"Rendering {len(files)} day(s):")
        ok = 0
        for f in files:
            if build_one(f.stem):
                ok += 1
        print(f"\nDone: {ok}/{len(files)} rendered.")
        write_inventory()
    elif args.date_range:
        start = datetime.fromisoformat(args.date_range[0])
        end = datetime.fromisoformat(args.date_range[1])
        ok, total = 0, 0
        cur = start
        from datetime import timedelta
        while cur <= end:
            total += 1
            if build_one(cur.strftime("%Y-%m-%d")):
                ok += 1
            cur += timedelta(days=1)
        print(f"\nDone: {ok}/{total} rendered.")
    elif args.date:
        build_one(args.date)
    else:
        ap.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()
