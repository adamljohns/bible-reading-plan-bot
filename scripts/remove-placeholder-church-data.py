#!/usr/bin/env python3
"""One-time cleanup (CID MBP-1202-CHPLACE): blank provable placeholder social
links and template-staff pastor data on docs/data/churches.json.

Scope (narrow, mechanical -- see scripts/_placeholder-social-classify.py):
  - facebook/instagram/youtube/twitter fields that are a platform home page,
    a site-builder/theme vendor's own account, or a share/login/intent URL.
    Field is DELETED (matches the dominant existing convention: 17312/17446
    records already carry no key at all for an absent social link, vs 134
    using "").
  - pastor fields, and pastors[] roster entries, whose name is EXACTLY one of
    the four known template-demo names (Ben Tompson, Jon Sparing, Nate Adams,
    Noah Allen) lifted verbatim from one church-website theme's Lorem-ipsum
    leadership page. `pastor` is set to "" (dominant convention: 2462/2521
    falsy records use "", not key deletion). `pastors` entries are filtered
    out; if that empties the array, the key is deleted (dominant convention:
    30579/30580 churches with no roster carry no key at all).

Never touches: website, phone, email, scores, ratings, reviews, or any other
field. Real names/accounts are never touched because the match is an exact,
case-sensitive string/path match against a short, hand-verified list.

Usage:
    python3 remove-placeholder-church-data.py <path-to-churches.json> [--apply]

Without --apply, prints a dry-run diff summary only.
"""
import argparse
import copy
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("classify", HERE / "lib" / "placeholder-social-classify.py")
classify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(classify)

TEMPLATE_STAFF_NAMES = {"Ben Tompson", "Jon Sparing", "Nate Adams", "Noah Allen"}


def clean_church(church):
    """Return (changed_bool, list_of_change_descriptions). Mutates church in place."""
    changes = []

    for field in classify.FIELDS:
        val = church.get(field)
        if classify.is_placeholder(val):
            del church[field]
            changes.append(f"deleted {field}={val!r}")

    pastor = church.get("pastor")
    if pastor in TEMPLATE_STAFF_NAMES:
        church["pastor"] = ""
        changes.append(f"cleared pastor={pastor!r}")

    roster = church.get("pastors")
    if isinstance(roster, list):
        kept = [p for p in roster if not (isinstance(p, dict) and p.get("name") in TEMPLATE_STAFF_NAMES)]
        removed = [p for p in roster if isinstance(p, dict) and p.get("name") in TEMPLATE_STAFF_NAMES]
        if removed:
            if kept:
                church["pastors"] = kept
            else:
                del church["pastors"]
            for p in removed:
                changes.append(f"removed pastors[] entry {p!r}")

    return (len(changes) > 0, changes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--apply", action="store_true", help="write the file; default is dry-run")
    ap.add_argument("--out", default=None, help="output path (default: overwrite in place when --apply)")
    args = ap.parse_args()

    with open(args.path) as f:
        data = json.load(f)

    before = copy.deepcopy(data)
    churches = data["churches"]
    total_church_changes = 0
    field_change_counts = {}
    changed_ids = []

    for c in churches:
        changed, changes = clean_church(c)
        if changed:
            total_church_changes += 1
            changed_ids.append(c.get("id"))
            for ch in changes:
                key = ch.split("=")[0].split(" ")[0] + " " + (ch.split(" ")[1] if "pastors[]" not in ch else "pastors[]")
                field_change_counts[key] = field_change_counts.get(key, 0) + 1

    print(f"churches touched: {total_church_changes}")
    print(f"before count: {len(before['churches'])}  after count: {len(churches)}")
    for k, v in sorted(field_change_counts.items()):
        print(f"  {k}: {v}")

    if args.apply:
        out_path = args.out or args.path
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"WROTE {out_path}")
    else:
        print("DRY RUN -- no file written. Pass --apply to write.")

    with open("/tmp/chplace-1202-changed-ids.json", "w") as f:
        json.dump(sorted(changed_ids), f, indent=2)


if __name__ == "__main__":
    main()
