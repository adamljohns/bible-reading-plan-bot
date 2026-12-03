#!/usr/bin/env python3
"""POP-1203-BRIEF — tests for the optional Citizen-watch civic_links feature.

Run:  python3 tests/test_civic_links.py
(no -I: imports scripts/ as a sibling package, same as the generator itself)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_reading_page_from_md as gen
import build_reading_index as idx

MENTION_TEXT = "Brother, the mayor of Fredericksburg leads our city well."

VALID_LINE = (
    '- mention: "the mayor of Fredericksburg" | name: Kerry Devine | '
    "office: Mayor of Fredericksburg | type: resolute_profile | "
    "url: https://usmcmin.com/candidates/va/kerry-devine.html"
)

FAILURES = []


def check(name, fn):
    try:
        fn()
        print(f"PASS  {name}")
    except AssertionError as e:
        FAILURES.append(name)
        print(f"FAIL  {name}: {e}")


def test_valid():
    links = gen.parse_civic_links([VALID_LINE], "2026-12-26", "citizen", MENTION_TEXT)
    assert len(links) == 1
    assert links[0]["name"] == "Kerry Devine"
    assert links[0]["link_type"] == "resolute_profile"


def test_missing_field():
    line = '- mention: "x" | name: Y | office: Z | type: resolute_profile'  # no url
    try:
        gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
        raise AssertionError("expected CivicLinkError for missing url")
    except gen.CivicLinkError:
        pass


def test_bad_link_type():
    line = VALID_LINE.replace("type: resolute_profile", "type: scorecard")
    try:
        gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
        raise AssertionError("expected CivicLinkError for bad link_type")
    except gen.CivicLinkError:
        pass


def test_bad_host_resolute():
    line = VALID_LINE.replace(
        "url: https://usmcmin.com/candidates/va/kerry-devine.html",
        "url: https://evil.example.com/kerry-devine.html",
    )
    try:
        gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
        raise AssertionError("expected CivicLinkError for bad resolute host")
    except gen.CivicLinkError:
        pass


def test_bad_host_government():
    line = (
        '- mention: "the mayor of Fredericksburg" | name: Y | office: Z | '
        "type: government_page | url: https://notgov.example.com/mayor"
    )
    try:
        gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
        raise AssertionError("expected CivicLinkError for bad government host")
    except gen.CivicLinkError:
        pass


def test_good_government_page():
    line = (
        '- mention: "the mayor of Fredericksburg" | name: Y | office: Z | '
        "type: government_page | "
        "url: https://va-fredericksburg.civicplus.com/directory/mayor"
    )
    links = gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
    assert links[0]["link_type"] == "government_page"


def test_mention_not_in_text():
    line = VALID_LINE.replace(
        '"the mayor of Fredericksburg"', '"the governor of Mars"'
    )
    try:
        gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
        raise AssertionError("expected CivicLinkError for mention not in text")
    except gen.CivicLinkError:
        pass


def test_html_escaping():
    line = (
        '- mention: "the mayor of Fredericksburg" | '
        'name: <script>evil()</script> | office: Mayor & Chief | '
        "type: resolute_profile | url: https://usmcmin.com/candidates/x.html"
    )
    links = gen.parse_civic_links([line], "d", "citizen", MENTION_TEXT)
    html = gen.render_civic_links(links)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "Mayor &amp;" in html or "Mayor &amp; Chief" in html


def test_render_label_and_no_score_wording():
    links = gen.parse_civic_links([VALID_LINE], "d", "citizen", MENTION_TEXT)
    html = gen.render_civic_links(links)
    assert ">View profile</a>" in html and "RESOLUTE Citizen profile" not in html
    for banned in ("score", "grade", "rating"):
        assert banned not in html.lower()


def test_no_links_renders_nothing():
    assert gen.render_civic_links([]) == ""


def test_narration_strip_no_leak_and_identical():
    base = (
        "\U0001f552 1500 Third Watch — The Citizen's Stand\n"
        "Intro line here.\n"
        "\U0001f4d6 Scripture — 2 Peter 1\n"
        "Some scripture text.\n"
        "\U0001f6e1️ Reflection for a R.E.S.O.L.U.T.E. Citizen — Steadfast\n"
        "Brother, the mayor of Fredericksburg leads well.\n\n"
        "⛏️ Personal Application — Steadfast\n"
        "• Pray for civic leaders.\n"
        "\U0001f64f Prayer\n"
        "Father, thank you.\n"
        "\U0001f6e1️ Watch Charge: Stand firm.\n"
    )
    with_links = base.replace(
        "⛏️ Personal Application",
        "\U0001f517 Civic Links\n" + VALID_LINE + "\n\n⛏️ Personal Application",
    )
    w1 = idx.split_watches(base)
    w2 = idx.split_watches(with_links)
    assert w1["third"] == w2["third"]
    assert "Civic Links" not in w2["third"]
    assert "Kerry Devine" not in w2["third"]


def test_civic_links_rejected_outside_citizen_watch():
    # render_watch raises if civic_links appears in a non-citizen watch.
    intro = ""
    body_lines = [
        "\U0001f517 Civic Links",
        VALID_LINE,
        "",
        "\U0001f64f Prayer",
        "Father, thank you.",
    ]
    try:
        gen.render_watch("2026-12-26", "father", intro, body_lines)
        raise AssertionError("expected CivicLinkError outside citizen watch")
    except gen.CivicLinkError:
        pass


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            check(name, fn)
    if FAILURES:
        print(f"\n{len(FAILURES)} FAILED: {FAILURES}")
        sys.exit(1)
    print("\nAll civic_links tests passed.")
