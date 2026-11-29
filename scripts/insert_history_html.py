#!/usr/bin/env python3
"""
insert_history_html.py — put a day's "This Day in American History" block into
its existing reading page WITHOUT re-rendering the rest of the page.

PJG-1129-HIST365. A full rebuild with build_reading_page_from_md.py on legacy
Jan/Feb days drops content the older renderer kept (2026-01-11 lost its
Situation Report; 2026-01-12 lost a whole First Watch reflection and
application). Until that renderer gap is fixed, history backfill must touch
only the history block on the page.

The block is read from data/readings/<date>.md (header line + prose), escaped
the way the renderer escapes it, and written as

    <div class="section history">
    <div class="section-label">🦅 This Day in American History — January 2</div>
    <p>…</p>
    </div>

inside the Third Watch section (id="citizen"), just before its share buttons
(or before </section> when the page has none). An existing history div in that
section is replaced, so the script is idempotent.

USAGE
  python3 scripts/insert_history_html.py 2026-01-02 [2026-01-03 ...]
  python3 scripts/insert_history_html.py --check 2026-01-02   # exit 1 if page differs
"""
import re
import sys
from html import escape
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
READINGS = REPO / "data" / "readings"
PAGES = REPO / "docs" / "readings"
HDR = "🦅 This Day in American History —"


def md_block(ds):
    lines = (READINGS / f"{ds}.md").read_text().splitlines()
    idx = [i for i, l in enumerate(lines) if l.strip().startswith(HDR)]
    if len(idx) != 1:
        raise SystemExit(f"{ds}: expected exactly one history header in md, found {len(idx)}")
    i = idx[0]
    body = []
    for l in lines[i + 1:]:
        if not l.strip():
            if body:
                break
            continue
        body.append(l.strip())
    if not body:
        raise SystemExit(f"{ds}: history header has no prose")
    return lines[i].strip(), " ".join(body)


def render(ds):
    head, body = md_block(ds)
    return ['<div class="section history">',
            f'<div class="section-label">{escape(head)}</div>',
            f'<p>{escape(body)}</p>',
            '</div>']


def apply(ds):
    p = PAGES / f"{ds}.html"
    old = p.read_text().splitlines()
    cs = [i for i, l in enumerate(old) if re.search(r'<section[^>]*id="citizen"', l)]
    if len(cs) != 1:
        raise SystemExit(f"{ds}: expected one citizen section, found {len(cs)}")
    ce = next(i for i in range(cs[0], len(old)) if old[i].startswith("</section>"))
    lines = list(old)
    hs = [i for i in range(cs[0], ce) if lines[i] == '<div class="section history">']
    for h in reversed(hs):  # drop any existing block (4 lines) in this section
        end = next(j for j in range(h + 1, ce) if lines[j] == "</div>" and lines[j - 1].startswith("<p>"))
        del lines[h:end + 1]
        ce -= end + 1 - h
    share = [i for i in range(cs[0], ce) if 'data-share-hash="citizen"' in lines[i]]
    at = share[-1] if share else ce
    lines[at:at] = render(ds)
    return p, old, lines


def main():
    check = "--check" in sys.argv
    dates = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not dates:
        raise SystemExit(__doc__)
    bad = 0
    for ds in dates:
        p, old, new = apply(ds)
        if check:
            same = old == new
            bad += not same
            print(f"  {ds}: {'ok' if same else 'DIFFERS'}")
        else:
            p.write_text("\n".join(new) + "\n")
            print(f"  {ds}: history block written ({len(new) - len(old):+d} lines)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
