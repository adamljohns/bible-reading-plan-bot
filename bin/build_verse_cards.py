#!/usr/bin/env python3
"""Render the Verse-of-the-Day share cards (1080x1350) under docs/assets/verse-cards/.

Source of truth is the VOTD_VERSES array in docs/bible.html: ref, text, card path and
the optional mbt flag (MOOP Blended Translation; everything else is NKJV).

Design (Principal, 2026-11-29): black field, thin gold frame, the ministry crest at the
top, "VERSE OF THE DAY", the verse in Playfair Display, gold rule, reference, translation,
and the ministry name spelled out in the footer:
    UNITING, SERVING, MENTORING AND COUNSELING MINISTRIES
    USMCMIN.ORG

Run:  ~/.openclaw/venvs/imagegen/bin/python3 bin/build_verse_cards.py [--only slug] [--check]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HTML = DOCS / "bible.html"
CREST = DOCS / "assets" / "images" / "usmc-crest-square-512.png"

W, H = 1080, 1350
BLACK = (0, 0, 0)
GOLD = (212, 175, 55)
WHITE = (255, 255, 255)
GRAY = (170, 170, 170)

HOME_FONTS = Path.home() / "Library" / "Fonts"
SERIF_CANDIDATES = [HOME_FONTS / "PlayfairDisplay[wght].ttf", Path("/System/Library/Fonts/NewYork.ttf")]
SANS_CANDIDATES = [
    HOME_FONTS / "Montserrat[wght].ttf",
    HOME_FONTS / "Montserrat-SemiBold.ttf",
    Path("/System/Library/Fonts/HelveticaNeue.ttc"),
    Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]


def pick(cands):
    for p in cands:
        if Path(p).exists():
            return str(p)
    raise SystemExit(f"no font found among {cands}")


SERIF_PATH = pick(SERIF_CANDIDATES)
SANS_PATH = pick(SANS_CANDIDATES)


def font(path: str, size: int, weight: int | None = None, index: int = 0) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(path, size, index=index)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def parse_votd() -> list[dict]:
    src = HTML.read_text(encoding="utf-8")
    m = re.search(r"var VOTD_VERSES = \[(.*?)\n\s*\];", src, re.S)
    if not m:
        raise SystemExit("VOTD_VERSES not found in docs/bible.html")
    out = []
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        ref = re.search(r"ref:'([^']*)'", line).group(1)
        text = re.search(r"text:'((?:\\'|[^'])*)'", line).group(1).replace("\\'", "'")
        card = re.search(r"card:'([^']*)'", line).group(1)
        mbt = "mbt:true" in line
        out.append({"ref": ref, "text": text, "card": card, "mbt": mbt})
    return out


def spaced(draw, xy_center_y, text, f, fill, tracking):
    """Draw letter-spaced text centred horizontally at y."""
    widths = [draw.textlength(ch, font=f) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = (W - total) / 2
    for ch, w in zip(text, widths):
        draw.text((x, xy_center_y), ch, font=f, fill=fill)
        x += w + tracking


def wrap(draw, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render(entry: dict, crest: Image.Image) -> Path:
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    # frame
    inset = 34
    d.rectangle([inset, inset, W - inset - 1, H - inset - 1], outline=(150, 125, 45), width=2)

    # crest (small, top centre)
    ch = 190
    c = crest.copy()
    c.thumbnail((ch, ch), Image.LANCZOS)
    im.paste(c, ((W - c.width) // 2, 92), c if c.mode == "RGBA" else None)

    # label
    f_label = font(SANS_PATH, 24, 600)
    spaced(d, 318, "VERSE OF THE DAY", f_label, GOLD, 7)

    # verse: shrink to fit the middle band
    text = "“" + entry["text"].strip() + "”"
    band_top, band_bottom = 390, 1020
    size = 68
    while True:
        f_verse = font(SERIF_PATH, size, 700)
        lines = wrap(d, text, f_verse, W - 2 * 150)
        lh = int(size * 1.26)
        if len(lines) * lh <= band_bottom - band_top or size <= 40:
            break
        size -= 2
    block_h = len(lines) * lh
    y = band_top + (band_bottom - band_top - block_h) / 2
    for ln in lines:
        d.text((W / 2, y), ln, font=f_verse, fill=WHITE, anchor="ma")
        y += lh

    # rule
    d.rectangle([W / 2 - 65, 1046, W / 2 + 65, 1049], fill=GOLD)

    # reference + translation
    f_ref = font(SANS_PATH, 36, 700)
    spaced(d, 1092, entry["ref"].upper(), f_ref, GOLD, 5)
    f_tr = font(SANS_PATH, 23, 500)
    spaced(d, 1156, "MBT" if entry["mbt"] else "NKJV", f_tr, GRAY, 6)

    # footer: ministry name spelled out + site
    f_foot = font(SANS_PATH, 19, 500)
    spaced(d, 1226, "UNITING, SERVING, MENTORING AND COUNSELING MINISTRIES", f_foot, GRAY, 3)
    spaced(d, 1262, "USMCMIN.ORG", f_foot, GRAY, 5)

    out = DOCS / entry["card"]
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "PNG", optimize=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="slug (file stem) to render")
    ap.add_argument("--check", action="store_true", help="parse and list, render nothing")
    a = ap.parse_args()
    entries = parse_votd()
    if a.check:
        for e in entries:
            print(("MBT " if e["mbt"] else "NKJV"), e["ref"], "->", e["card"])
        return 0
    crest = Image.open(CREST).convert("RGBA")
    n = 0
    for e in entries:
        if a.only and Path(e["card"]).stem != a.only:
            continue
        p = render(e, crest)
        n += 1
        print("wrote", p.relative_to(ROOT), f"{p.stat().st_size//1024}k")
    print(f"{n} card(s); serif={SERIF_PATH} sans={SANS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
