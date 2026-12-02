#!/usr/bin/env python3
"""Mechanical, narrow placeholder-social classifier for church directory records.
Shared by the audit/recount script and the one-time cleanup script so both use
the exact same rule. Matches ONLY platform home pages, site-builder/theme vendor
accounts, and share/login/intent paths that are provably not a specific church's
own account. Bare handles, specific videos/playlists, and location pages with a
church-specific suffix are NOT matched (kept).
"""
import re
from urllib.parse import urlsplit

# host -> set of exact normalized paths (lowercase, no trailing slash, no query)
# that are known platform-default / vendor-theme / share-intent destinations.
PLACEHOLDER_PATHS = {
    "facebook.com": {
        "", "/pages", "/people", "/groups", "/wordpresscom", "/wix",
        "/search", "/profile.php", "/2008",
    },
    "instagram.com": {
        "/wix", "/squarespace", "/sharefaith_official", "/explore",
        "/faithstreetapp", "/accounts", "/reel",
    },
    "youtube.com": {
        "", "/user/wix",
    },
    "x.com": {
        "/wix", "/faithstreet", "/wordpressdotcom",
    },
    "twitter.com": {
        "/wix", "/faithstreet", "/wordpressdotcom",
    },
}

_HOST_STRIP = re.compile(r"^(www\.|m\.)")


def normalize_host(host):
    host = (host or "").lower()
    return _HOST_STRIP.sub("", host)


def normalize_path(path):
    path = (path or "")
    path = path.rstrip("/")
    return path.lower()


def is_placeholder(value):
    """Return True iff `value` is a provable placeholder per the narrow rule above."""
    if not isinstance(value, str) or not value.strip():
        return False
    v = value.strip()
    # Bare handles (no scheme, no slash) are never flagged -- real per-church handles
    # frequently stored this way (e.g. "austinoakschurch").
    if "://" not in v:
        return False
    try:
        parts = urlsplit(v)
    except ValueError:
        return False
    host = normalize_host(parts.netloc)
    if host not in PLACEHOLDER_PATHS:
        return False
    path = normalize_path(parts.path)
    # Query string present on a path we only allow bare (e.g. youtube.com/watch?v=...,
    # youtube.com/playlist?list=...) means it is NOT the generic placeholder -- a
    # video/playlist link is real content. Only flag when there is no query/fragment
    # riding along with an exact-match empty/known vendor path.
    if parts.query or parts.fragment:
        return False
    return path in PLACEHOLDER_PATHS[host]


FIELDS = ("facebook", "instagram", "youtube", "twitter")

if __name__ == "__main__":
    import json
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "docs/data/churches.json"
    with open(path) as f:
        data = json.load(f)
    churches = data["churches"]
    rows = []
    for c in churches:
        for field in FIELDS:
            val = c.get(field)
            if is_placeholder(val):
                rows.append((c.get("id"), c.get("name"), field, val))
    by_church = {}
    for cid, name, field, val in rows:
        by_church.setdefault(cid, []).append(field)
    print(f"total placeholder fields: {len(rows)}")
    print(f"distinct churches: {len(by_church)}")
    from collections import Counter
    fc = Counter(f for _, _, f, _ in rows)
    print("by field:", dict(fc))
