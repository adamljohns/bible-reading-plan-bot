#!/usr/bin/env python3
"""
generate_reading_local.py — Author one day's MOOP daily reading via the LOCAL
LM Studio model, ONE WATCH PER CALL (reliable, bounded), then assemble.

Why watch-by-watch: a single ~27K-char request to the local MoE model truncated
~3/4 of the time. Five small focused calls each complete reliably. It also lets
each prompt carry only a STRUCTURAL skeleton (not the full canonical prose), which
prevents the model from copying example content.

SCRIPTURE IS NOT GENERATED (PJG-0915-WIS5, 2026-09-15). The prompt's "render
only this passage" line was never a guard — it is an instruction, and the model
disregarded it. The 2026-05-30 bulk backfill (295 days) produced blocks labeled
"Proverbs 15" that paraphrased the chapter and amplified it with thematically
related verses from Job 19, Job 42, Numbers 23, Isaiah 52 and Exodus 20:12; one
of those shipped to the Principal on 2026-09-15. A model asked to recite a
chapter it only approximately knows will do exactly that.

The Scripture block is now pasted from the canonical text already in this repo
(docs/assets/chapters/) after each watch returns, so the model cannot author
Scripture at all. It still writes Context, Reflection, Application and Prayer,
which is where cross-references belong.

Content flows model->file; only a short status line is printed.

USAGE
    python3 scripts/generate_reading_local.py 2026-03-05
    python3 scripts/generate_reading_local.py 2026-03-05 --model qwen/qwen3.6-35b-a3b --port 1234
"""
import argparse
import json
import re
import sys
import urllib.request
import urllib.error
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
READINGS = REPO / "data" / "readings"
PASSAGES = Path("/tmp/backfill-passages.json")
MONTHS = ["", "January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]
SEP = "⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻"

# PJG-0826-HAPPY1 — First Watch letter is weekday, not passage vibe.
# Mon Honest · Tue Honors · Wed Abiding · Thu Adoring · Fri Protecting · Sat Providing · Sun Yields
# Ban collapsing onto Protecting/Providing because the text sounds like authority or bread.
HAPPY_WEEKDAY = {
    0: "Honest",
    1: "Honors",
    2: "Abiding",
    3: "Adoring",
    4: "Protecting",
    5: "Providing",
    6: "Yields",
}

# One-title prayer closes (PJG-0810-PRAYSWEEP1 / rewrite-rules item 8).
# NEVER emit "Jesus Christ, my Lord Jesus Christ" or "my Lord and Commander".
PRAYER_CLOSES = {
    "wisdom": "In Jesus' name, I pray. Amen.",
    "first": "In the name of Jesus Christ, I pray. Amen.",
    "second": "Through Christ my Savior, I pray. Amen.",
    "third": "In the name of the risen Lord Jesus, I pray. Amen.",
    "peace": "In the name of Christ our King, I pray. Amen.",
}

# PJG-1109-PRAY2 — Principal 2026-11-09: vary opening address, Spirit line and close
# per Watch. Rotated by day of year (deterministic on rerun). One Christ title per close.
PRAYER_CLOSE_POOLS = {
    "wisdom": ["In Jesus' name, I pray. Amen.",
               "In the name of Christ, who is made unto us wisdom, I pray. Amen.",
               "In Jesus' name. Amen."],
    "first": ["In the name of Jesus Christ, I pray. Amen.",
              "In the name of Christ, who loved the church, I pray. Amen.",
              "For the glory of Christ, I pray. Amen."],
    "second": ["Through Christ my Savior, I pray. Amen.",
               "Through Jesus Christ, Your Son, I pray. Amen.",
               "In Jesus' name, I pray. Amen."],
    "third": ["In the name of the risen Lord Jesus, I pray. Amen.",
              "In the name of Christ the King, I pray. Amen.",
              "In the name of Jesus, who reigns, I pray. Amen."],
    # Principal 2026-12-03: no "for the sake of Christ" closes; it sounds like the careless oath.
    "peace": ["In the name of Christ our King, I pray. Amen.",
              "In the name of Jesus, my Shepherd, I pray. Amen.",
              "Through Jesus Christ our Lord, I pray. Amen."],
}
PRAYER_OPENINGS = {
    "wisdom": ["Lord God, giver of wisdom", "Father of lights",
               "O LORD, who gives wisdom to all who ask", "Lord"],
    "first": ["Lord God, who made us male and female",
              "Lord Jesus, who loved the church and gave Yourself for her", "Father", "Lord"],
    "second": ["Dear Heavenly Father", "Our Father in heaven", "Abba, Father", "Father of mercies"],
    "third": ["God on high", "Mighty King", "Sovereign Lord",
              "Judge of all the earth"],
    "peace": ["Lord of peace", "Shepherd of my soul", "O LORD, my keeper", "Faithful God"],
}
SPIRIT_LINE_EXAMPLES = [
    "By the power of Your Holy Spirit, ...",
    "Let Your Holy Spirit strengthen me to ...",
    "Thank You for the Spirit's prompting; make me quick to obey it when ...",
    "Fill me with Your Spirit, that I may ...",
    "Holy Spirit, work in me to ...",
    "Let the Spirit who raised Christ from the dead give me strength to ...",
]


def prayer_pick(pool, on_date):
    return pool[on_date.timetuple().tm_yday % len(pool)]

# PJG-1001-INTRO1 originally fixed all three relational-watch openings. Adam's
# 2026-11-21 ear review retired the fixed Father/Citizen formulas: "take up the
# charge" and "stand firm" had become audible boilerplate. The Husband's Post
# retains its station opener; Father and Citizen now begin from the passage.
WATCH_OPENING_EFFECTIVE = date(2026, 10, 2)
WATCH_OPENING_PREFIXES = {
    "first": "Brother, stand your post",
}

WATCH_INTRO_RULES = {
    "second": (
        "Begin from this passage's own claim, image, duty, or tension. Vary the syntax across the week. "
        "Do NOT begin with the retired stock formulas 'Brother, take up the charge' or 'Brother, stand firm'."
    ),
    "third": (
        "Begin from this passage's own civic claim, image, duty, or tension. Vary the syntax across the week. "
        "The watch title already contains 'Stand'; do NOT force 'stand firm' into the opening or repeat it."
    ),
}

WATCH_HEADER_GLYPHS = {"second": "🕚", "third": "🕒"}


def watch_intro(text: str, watch_key: str) -> str:
    """Return the first nonblank line after a Father/Citizen header."""
    glyph = WATCH_HEADER_GLYPHS.get(watch_key)
    if not glyph:
        return ""
    lines = text.splitlines()
    header_idx = next(
        (i for i, line in enumerate(lines) if line.strip().startswith(glyph)),
        None,
    )
    if header_idx is None:
        return ""
    return next(
        (lines[i].strip() for i in range(header_idx + 1, len(lines)) if lines[i].strip()),
        "",
    )


def intro_stem(intro: str) -> str:
    """Normalize the opening three-word stem for a seven-day variety gate."""
    intro = re.sub(r"^Brother(?: Adam)?,\s*", "", intro, flags=re.I)
    words = re.findall(r"[A-Za-z]+", intro.lower())
    return " ".join(words[:3])


def recent_watch_openings(watch_key: str, on_date: date, days: int = 6) -> list[str]:
    """Read the preceding six authored openings for prompt context and QA."""
    out = []
    for offset in range(1, days + 1):
        path = READINGS / f"{on_date - timedelta(days=offset):%Y-%m-%d}.md"
        if not path.exists():
            continue
        intro = watch_intro(path.read_text(encoding="utf-8"), watch_key)
        if intro:
            out.append(intro)
    return out

# Household birthdays for age math (do not hardcode stale ages).
BIRTHDAYS = {
    "Gideon": date(2006, 8, 16),
    "Boaz": date(2011, 7, 19),
    "Shiloh": date(2021, 1, 13),
}


def age_on(name: str, on: date) -> int:
    b = BIRTHDAYS[name]
    years = on.year - b.year
    if (on.month, on.day) < (b.month, b.day):
        years -= 1
    return years


def enforce_watch_opening(text: str, watch_key: str, on_date: date) -> str:
    """Apply the role-specific opening while retaining the authored sentence."""
    prefix = WATCH_OPENING_PREFIXES.get(watch_key)
    if not prefix or on_date < WATCH_OPENING_EFFECTIVE:
        return text

    lines = text.splitlines()
    header_glyph = {"first": "🕖", "second": "🕚", "third": "🕒"}[watch_key]
    header_idx = next(
        (i for i, line in enumerate(lines) if line.strip().startswith(header_glyph)),
        None,
    )
    if header_idx is None:
        return text
    intro_idx = next((i for i in range(header_idx + 1, len(lines)) if lines[i].strip()), None)
    if intro_idx is None or lines[intro_idx].lstrip().startswith("📖 Scripture"):
        return text

    intro = lines[intro_idx].strip()
    if intro.startswith(f"{prefix}:"):
        return text

    # Remove only a generic salutation; the substantive, passage-specific
    # sentence remains intact after the role opening.
    continuation = re.sub(r"^Brother(?: Adam)?,\s*", "", intro, count=1, flags=re.I)
    lines[intro_idx] = f"{prefix}: {continuation}"
    out = "\n".join(lines)
    if text.endswith("\n"):
        out += "\n"
    return out


# Per-watch structural spec. order matters.
WATCHES = [
    {"key": "wisdom", "passage": "wisdom",
     "header": "🌅 0600 Morning Wisdom",
     "summary": "🧭 Context Summary",
     "refl": "🛡️ Reflection for a REAL MAN — {TRAIT}",
     "traitset": "exactly one REAL MAN spine item that fits THIS passage: Rejects Passivity, Engages Intentionally, Accepts Responsibility, Leads Courageously, Manages Faithfully, Accounts Accurately, Never Quits — NOT a unisex virtue such as Trusts God / Studies Scripture / Is Grateful",
     "prayer": "🙏 Prayer", "close": "🛡️ Watch Charge:", "extra": ""},
    {"key": "first", "passage": "first",
     "header": "🕖 0700 First Watch — The Husband's Post",
     "summary": "🗺️ Briefing Summary",
     "refl": "❤️ Reflection for Your Wife — H.A.P.P.Y. Husband — {TRAIT}",
     "traitset": "WEEKDAY LETTER ONLY — Mon Honest · Tue Honors · Wed Abiding · Thu Adoring · Fri Protecting · Sat Providing · Sun Yields. Do NOT pick by passage theme.",
     "prayer": "🙏 Prayer", "close": "🛡️ Watch Charge:",
     "extra": "Speak to Adam's marriage to his wife Maria. In reflection, address the HUSBAND as 'you' "
              "(the man reading). Maria is protected/served — never the headship addressee. "
              "NEVER write 'As the head of your home, Maria' or any line that makes Maria the 'you' of headship."},
    {"key": "second", "passage": "second",
     "header": "🕚 1100 Second Watch — The Father's Charge",
     "summary": "🗺️ Field Notes",
     "refl": "👨‍👧 Reflection for Your Children — F.U.L.F.I.L.L.E.D. Father — {TRAIT}",
     # PJG-1010-FUL1: canon letters per usmcmin.org/fulfilled-father.html. Not Forgiving /
     # Instructing / Disciplining. Teaching the faith is D = Discipling.
     "traitset": "exactly one FULFILLED letter, spelled exactly: Faithful, Understanding, Loving, Fun, Intentional, Listening, Leading, Encouraging, Discipling. Never Forgiving, Instructing, or Disciplining; teaching the faith is Discipling",
     "prayer": "🙏 Prayer", "close": "🛡️ Watch Charge:",
     "extra": "VOICE LOCK PJG-0821-FAT1: this reflection is for the FATHER to read ABOUT his children — "
              "never a letter TO them. NEVER open with 'Dear Gideon' / 'listen closely to your father'. "
              "Address Adam as 'you'. Name each child in the third person, correctly gendered: SONS Gideon "
              "({GIDEON_AGE}) and Boaz ({BOAZ_AGE}); DAUGHTER Shiloh ({SHILOH_AGE}). Use she/her for Shiloh "
              "and aim her guidance at godly young womanhood (gentleness, modesty, a quiet and gentle spirit), "
              "never manhood. When grouping all three, say 'sons and daughter' or 'children', never 'sons'. "
              "Compute ages from birthdays only; do not invent ages. Prayer close MUST be "
              "'Through Christ my Savior, I pray. Amen.' (my, not our)."},
    {"key": "third", "passage": "third",
     "header": "🕒 1500 Third Watch — The Citizen's Stand",
     "summary": "🛰️ Situation Report",
     "refl": "🛡️ Reflection for a R.E.S.O.L.U.T.E. Citizen — {TRAIT}",
     "traitset": "exactly one of: Responsible, Engaged, Steadfast, Obedient, Loyal, Upright, Trustworthy, Enduring",
     "prayer": "🙏 Prayer", "close": "🛡️ Watch Charge:",
     "extra": "The reflection has THREE sub-paragraphs headed exactly 'Fredericksburg (local)', 'Virginia (state)', 'United States (nation)'. After the Personal Application place '🦅 This Day in American History — {MD}' with two accurate, well-documented historical events you are confident are real and correctly dated. Prefer edifying, encouraging, providential events (courage, faith, sacrifice, founding virtue, godly men and their deeds). When the honest event for this date is tragic or dark, give it a REDEMPTIVE spin — frame it under God's sovereignty, the call to repentance, or enduring hope. NEVER frame history through a social-justice, grievance, victimhood, or 'woke' lens. Do NOT choose civil-rights-movement, racial-liberation, feminist, labor-agitation, or protest-movement events or figures (such as Malcolm X, marches, or 'liberation' movements). Choose instead from founding and constitutional milestones, military valor and sacrifice, exploration and the frontier, invention and honest industry, Christian missions and revival, conservation of God's creation, or acts of personal courage and faith. EVENT SELECTION MUST SERVE TODAY'S THIRD-WATCH SCRIPTURE: choose events whose actual facts illustrate, warn against, or apply a specific command, doctrine, virtue, or sin in the passage. End with a bridge sentence that explicitly names or closely echoes that scriptural teaching; merely repeating the R.E.S.O.L.U.T.E. trait or attaching a generic moral is not enough. If no event on that date can be responsibly tied to the passage, choose a different well-documented event rather than forcing the connection. Verify the date and facts are correct."},
    {"key": "peace", "passage": "peace",
     "header": "🌙 2100 Evening Peace",
     "summary": None,
     "refl": "🌾 Reflection for a Man of God",
     "traitset": None,
     "prayer": "🙏 Prayer", "close": "🛡️ Watch Charge:",
     "extra": "PJG-0824-PEACE1: header exactly '🌾 Reflection for a Man of God'. Reflection is pastor-to-the-man: you/your only — ban I/me/my/mine as the reflection speaker. Prayer stays first person (I/me/my) to God; one complete sentence per line; last line exactly the close line given in item 11 No summary block and no Personal Application bullets. After the scripture and a ⸻ rule, write the 🌾 reflection weaving the three roles in three short paragraphs (one each beginning 'As a HAPPY husband,', 'As a FULFILLED father,', 'As a RESOLUTE citizen,'), then the prayer, then the Watch Charge. Diction = what Adam / a pastor would say aloud. Ban comic-book 'the Avenger' and do not repeat 'the avenger' in the reflection (say enemy/foe). Ban 'O the LORD' — write 'O LORD, our Lord'."},
]

VOICE = (
    "VOICE LOCKS: direct, masculine, Reformed (1689 LBCF), military-pastoral; address the reader as "
    "'brother' several times. Capitalize EVERY pronoun referring to God EVERYWHERE, including inside the "
    "quoted scripture text (He, Him, His, Himself, You, Your, Yours, Me, My, Mine, Who) — even in Psalms "
    "addressed to God. DIVINE NAME FIDELITY: where the underlying text has the covenant name YHWH "
    "(rendered 'the LORD' in small-caps tradition / KJV), you MUST render it 'the LORD' — never "
    "substitute an epithet like 'the Most High', 'the Eternal', 'the Almighty', or 'the Everlasting' "
    "for the personal covenant name. Reserve 'God' for Elohim, 'the Most High' for Elyon, 'the Almighty' "
    "for El-Shaddai, and use those ONLY where the original actually has them. NEVER write 'Yahweh'. "
    "Em-dashes SPARINGLY; use commas at least half the time. Concrete actions over "
    "ornament. SCRIPTURE RENDERING: render every passage to be MOST TRUE TO THE ORIGINAL MEANING while "
    "LIGHTLY AMPLIFIED FOR APPLICATION — faithful first, then illumined. Capture the full sense (never "
    "wooden word-for-word literalism, never loose paraphrase that drifts from the meaning); let the "
    "wording land with the interpretive clarity that drives a man toward obedience, and never soften the "
    "hard edge of the text. POETRY in sense-lines, NARRATIVE in clean prose; NO verse numbers.\n"
    "FRESH LANGUAGE: write THIS watch's closing imperative (Watch Charge only) and its "
    "reflection rooted in the SPECIFIC images, names, and scene of today's passage. Do NOT reach for "
    "stock closers — in particular NEVER use the worn phrase 'hold the line against the tide of "
    "compromise' or its close variants; coin a fresh nautical/military image from this text instead.\n"
    "REFLECTION OPENER VARIETY: Do NOT default to 'Brother, look', 'Brother, look at', 'look to', "
    "or 'look closely'. Open naturally with the text's claim, tension, scene, or question, or choose "
    "a fitting verb such as consider, notice, think about, weigh, remember, trace, picture, hear, "
    "mark, or reflect on. Do not repeat the same imperative opener used on the adjacent reading day. "
    "Use 'look' only when literal sight, vision, beholding, watching, eyes, or seeing is integral to "
    "the passage; even then, vary the syntax rather than relying on a stock formula.\n"
    "WORLDVIEW: This is explicitly patriarchal, biblical-manhood Reformed content (1689 LBCF) that "
    "celebrates and promotes biblical manhood — male headship, godly fatherhood, the protective and "
    "providing duties of a husband, and a man's covenant responsibility before God. Promote that vision "
    "warmly and without apology. This is biblical PATRIARCHY (father-rule under God), stronger than and "
    "surpassing mere 'complementarianism', and it explicitly REJECTS feminism and egalitarianism as "
    "errors to be named, not accommodated. Do NOT inject modern social-justice, egalitarian, feminist, 'woke', or "
    "progressive-political framing of any kind, and do not hedge or soften the patriarchal vision. "
    "Avoid loaded sociological vocabulary such as 'marginalized', 'privilege', 'systemic', 'social "
    "justice', 'oppressed classes', or 'underrepresented' even when describing a biblical outcast — use "
    "plain, timeless words like lowly, outcast, rejected, despised, or downtrodden instead. "
    "Do NOT use egalitarian framing such as 'the gospel transcends gender/ethnic/social barriers', "
    "'neither male nor female' applied to flatten roles, or any language that dissolves the distinction "
    "between men's and women's God-given roles. When the gospel reaches an outsider (a Samaritan, a "
    "Gentile, a sinner), frame it as God's sovereign grace reaching the undeserving — never as 'breaking "
    "down barriers' — and keep male headship and patriarchal role distinctions fully intact.\n"
    "COVENANT & FULFILLMENT: This is confessionally Reformed covenant theology, NOT dispensational. "
    "Christ is the true Israel and the fulfillment of every promise made to Israel (2 Cor 1:20); the "
    "church of believers from every nation is the Israel of God (Gal 6:16; Rom 9:6-8). The modern "
    "secular nation-state of Israel is an ordinary geopolitical state, NOT a covenant people or a "
    "locus of unfulfilled redemptive promise; never frame it as God's chosen nation and never import "
    "Christian-Zionist or dispensational expectation. Rabbinic (Talmudic) Judaism is a post-Temple "
    "religion that rejects Jesus as Messiah and is therefore not the faith of Moses and the prophets, "
    "which pointed to Christ (John 5:46); where it is in view, answer it with the gospel and a longing "
    "for its people's salvation (Rom 10:1), never ethnic contempt.\n"
    "SEXUAL ETHICS: Marriage is the one-flesh union of one man and one woman, grounded in creation "
    "(Gen 1-2; Matt 19). Homosexual practice and LGBTQ ideology are rebellion against God's created "
    "order, condemned by the Law and the Apostles (Lev 18:22; Rom 1:24-27; 1 Cor 6:9-11) and answered "
    "by the gospel that washes and remakes sinners (1 Cor 6:11). Locate the source of this rebellion "
    "where Scripture does, in the suppression of truth, idolatry, and the debased mind of a fallen "
    "world (Rom 1), NOT in any ethnic group or bloodline.\n"
    "SCOPE GUARD: Raise the covenant/Israel and sexual-ethics themes ONLY when today's passage "
    "naturally raises them; never force them into a reading that does not call for them.\n"
    "MEN-ONLY APPS (PJG-0816-MEN1 / rewrite-rules item 15 — HARD from 2026-08-17): Personal Application "
    "is for men. Unisex virtue belongs in another devotion, not this Watch. If a bullet would preach "
    "unchanged to a women's study, rewrite it on the REAL MAN spine before ship.\n"
    "REFLECTION PERSON (PJG-0824-PEACE1 — HARD from 2026-08-25): Reflections are FOR the man and "
    "read TO him. His voice is the pastor. Write you/your. Ban I/me/my/mine as the reflection speaker "
    "on ALL watches. Prayer stays I/me/my to God. Peace heading is Reflection for a Man of God. "
    "Ban comic-book the Avenger in reflection (say enemy/foe). Ban 'O the LORD' — write 'O LORD, our Lord'.\n"
    "ACCOUNTABILITY ORDER (Principal 2026-11-28, HARD): direct deep hidden sin and vulnerable accountability to "
    "trusted godly MEN, not to the wife as his primary accountability partner. He must tell his wife the truth, own and "
    "apologize for wrongs done to her, and maintain transparent household finances; but never tell him to unload every "
    "secret burden, failure, temptation, or confession onto her. Do not transfer a man's burden to the woman.\n"
    "DICTION: use 'preference' only in its ordinary dictionary sense of choosing one thing over another, and only when "
    "that weaker category is actually intended. Never use it to soften a command, conviction, duty, or principle. Use "
    "shade/shaded only for literal shelter from light or when the Scripture itself uses that image, not as vague jargon."
)


def build_watch_messages(w, ref, month, daynum, on_date: date):
    system = (
        "You are a Reformed Baptist pastor-writer composing ONE section of a daily devotional for a "
        "Marine-veteran father. You write reverent, wholesome content. Output ONLY the finished markdown "
        "for this one section — no preamble, no commentary, no code fences, no reasoning, no notes."
    )
    g_age = age_on("Gideon", on_date)
    b_age = age_on("Boaz", on_date)
    s_age = age_on("Shiloh", on_date)
    close_line = prayer_pick(PRAYER_CLOSE_POOLS[w["key"]], on_date)
    open_addr = prayer_pick(PRAYER_OPENINGS[w["key"]], on_date)
    parts = []
    parts.append(f"Write ONE watch of a daily Bible reading. Output ONLY its markdown, starting with the exact header line below and ending with the {w['close']} line.\n")
    parts.append("EXACT SECTION ORDER:")
    parts.append(f"1. Header line, exactly: {w['header']}")
    opening_prefix = WATCH_OPENING_PREFIXES.get(w["key"])
    if opening_prefix and on_date >= WATCH_OPENING_EFFECTIVE:
        parts.append(
            f"2. Then ONE original sentence introducing today's theme. It MUST begin exactly "
            f"'{opening_prefix}:' and continue with passage-specific language; do NOT flatten the "
            "rest of the sentence into a stock intro or echo this instruction text."
        )
    else:
        intro_rule = WATCH_INTRO_RULES.get(w["key"], "")
        parts.append(
            "2. Then ONE original sentence introducing today's theme — write the actual sentence; "
            "do NOT echo this instruction text. " + intro_rule
        )
        recent = recent_watch_openings(w["key"], on_date)
        if recent:
            parts.append(
                "   SEVEN-DAY VARIETY GATE: do not reuse the opening three-word stem from any of these "
                "recent authored introductions: " + " | ".join(recent)
            )
    parts.append(f"3. A line exactly: 📖 Scripture — {ref}")
    parts.append(
        f"4. The scripture text of {ref} ONLY. Named passage owns Scripture. "
        "ONE translation pass, BTE NKJV primary. Do NOT dump a second English dress "
        "of the same verse (e.g. soft answer then gentle answer). Do NOT import "
        "unlabeled verses from any other chapter. Cross-refs belong in Context/Reflection only."
    )
    parts.append("5. A line with a single ⸻ character.")
    if w["summary"]:
        parts.append(f"6. A line exactly: {w['summary']}\n   then 2-4 sentences placing the passage.")
        parts.append("7. A line with a single ⸻ character.")
    trait_line = w["refl"]
    if w["key"] == "first":
        letter = HAPPY_WEEKDAY[on_date.weekday()]
        trait_line = w["refl"].replace("{TRAIT}", letter)
        parts.append(f"8. The reflection header exactly: {trait_line}")
        parts.append(
            f"   HARD PJG-0826-HAPPY1: HAPPY Husband trait is the WEEKDAY letter, not a passage-theme pick. "
            f"Today is {on_date.strftime('%A')} so the letter is {letter}. "
            "Preach THIS passage UNDER that letter. "
            "Do NOT choose Protecting or Providing because the text sounds like authority, vineyard, bread, or warfare."
        )
    elif w["traitset"]:
        parts.append(f"8. The reflection header exactly in this form: {trait_line}  (choose {w['traitset']} as the trait, fitting THIS passage).")
    else:
        parts.append(f"8. The reflection header exactly: {trait_line}")
    parts.append("9. 2-4 paragraphs of reflection in the voice below. PJG-0824-PEACE1: address the man as you/your. Do NOT write I/me/my/mine as the reflection speaker. Prayer (step 11) stays I/me/my to God.")
    if w["key"] == "first":
        letter = HAPPY_WEEKDAY[on_date.weekday()]
        parts.append(
            f"10. A line exactly: ⛏️ Personal Application — {letter}  then THREE parts, in order (PJG-1116-EAR3 refined 16:18, Principal HARD): (1) ONE '• ' bullet: the ONE concrete action he does HIMSELF today; (2) a prayer line beginning exactly 'Pray: ' (one sentence to God tied to that action); (3) OPTIONALLY ONE '• ' bullet for ONE item he can hand to someone else, starting exactly 'Delegate: '. Never a second do-it-yourself action and never more than one Delegate. "
            "Each bullet must be rooted in a SPECIFIC image, name, command, or scene from TODAY's passage "
            "(not generic spiritual advice that could attach to any text), and name a concrete, doable step. "
            "MEN-ONLY REAL MAN GATE (rewrite-rules item 15 / PJG-0816-MEN1 — HARD from 2026-08-17): "
            "every Personal Application bullet must be specifically for men. Prefer the REAL MAN spine as the MOVE: "
            "Reject passivity · Engage consistently/intentionally · Accept responsibility · Lead courageously · "
            "Manage faithfully · Account accurately · Never quit. "
            "QA: if a bullet would preach unchanged to a women's Bible study, it FAILS — rewrite. "
            "Fail class: generic trust-God / Strong Tower / unisex virtue (women should trust God too). "
            "Husband/father nouns are not enough if the MOVE is still a unisex devotion. "
            "PROVEN overlap: do not target traits women already commonly carry (Principal example: open / honest). "
            "Exhort what men must be told to become. Role-aware still holds (husband / father / citizen by watch). "
            f"HARD PJG-0826-HAPPY1: heading letter is {letter} (weekday lock). Preach the vineyard/text UNDER that letter."
        )
    elif w["key"] != "peace":
        parts.append("10. A line exactly: ⛏️ Personal Application — {same trait}  then THREE parts, in order (PJG-1116-EAR3 refined 16:18, Principal HARD): (1) ONE '• ' bullet: the ONE concrete action he does HIMSELF today; (2) a prayer line beginning exactly 'Pray: ' (one sentence to God tied to that action); (3) OPTIONALLY ONE '• ' bullet for ONE item he can hand to someone else, starting exactly 'Delegate: '. Never a second do-it-yourself action and never more than one Delegate. "
                     "Each bullet must be rooted in a SPECIFIC image, name, command, or scene from TODAY's passage "
                     "(not generic spiritual advice that could attach to any text), and name a concrete, doable step. "
                     "MEN-ONLY REAL MAN GATE (rewrite-rules item 15 / PJG-0816-MEN1 — HARD from 2026-08-17): "
                     "every Personal Application bullet must be specifically for men. Prefer the REAL MAN spine as the MOVE: "
                     "Reject passivity · Engage consistently/intentionally · Accept responsibility · Lead courageously · "
                     "Manage faithfully · Account accurately · Never quit. "
                     "QA: if a bullet would preach unchanged to a women's Bible study, it FAILS — rewrite. "
                     "Fail class: generic trust-God / Strong Tower / unisex virtue (women should trust God too). "
                     "Husband/father nouns are not enough if the MOVE is still a unisex devotion. "
                     "PROVEN overlap: do not target traits women already commonly carry (Principal example: open / honest). "
                     "Exhort what men must be told to become. Role-aware still holds (husband / father / citizen by watch). "
                     "Wisdom uses REAL MAN, not a gender-neutral virtue as the application heading.")
    parts.append(
        f"11. The prayer: a line exactly '{w['prayer']}' then a PERSONAL first-person prayer (I/me/my only — "
        f"never we/us/our as the praying subject; never 'Brother Adam' or any self-vocative; never 'this father'). "
        f"The praying man is ONE man: heir, not heirs; head, not heads; a husband, a father, and a citizen, "
        f"never husbands/fathers/citizens. "
        f"Open the prayer addressing God exactly as '{open_addr},' (then continue the sentence). "
        f"Include ONE line asking the Holy Spirit's help, worded freshly for today's text in the spirit of these "
        f"examples (do NOT copy one verbatim): {' | '.join(SPIRIT_LINE_EXAMPLES)}. "
        f"Never 'activate', 'tap into', 'channel', or 'Your energy' about God or the Spirit. Write ONE complete sentence per line "
        f"(item 9 — do not glue sentences), and close with EXACTLY: "
        f"'{close_line}' — one Christ title only, last line. BANNED closes: 'my Lord Jesus Christ', 'my Lord and Commander', "
        f"any double full Christ title stack, 'we pray'. "
        f"BANNED stock line (1 Cor 15:58 may be the scripture of the day; it is not a closer): "
        f"'labor in the Lord is not in vain' and close variants. Do not use it in reflection, application, or prayer. "
        f"TRUE TENSE (Principal 2026-11-13, HARD): the man praying is a JUSTIFIED BELIEVER. Confess his former state "
        f"(guilty, condemned, dead in sin, no fear of God, enemy, under wrath, mouth stopped) in the PAST tense only: "
        f"'I was guilty... You stopped my mouth... there was no fear of God before my eyes.' Present-tense confession only "
        f"for sins a believer still commits ('I confess I still...', 'forgive me where I have...'), and never invent specific "
        f"present sins. Standing in grace is present tense ('I am justified / forgiven / Your son'). "
        f"SIN / ERROR DISTINCTION (Principal 2026-11-28, HARD): reserve 'forgive me' and 'I repent' for "
        f"conduct Scripture clearly identifies as sin. When the man may simply be mistaken, pray 'correct my judgment', "
        f"'show me where I am wrong', or 'make me teachable' instead. Do not turn every error into an accusation of sin. "
        f"Do not assign fear, anxiety, or panic to Adam merely because the news or circumstances are serious; never write "
        f"that the news frightens him. Exhort courage where the passage requires it without inventing his emotional state. "
        f"BANNED: 'I stand guilty', 'I am condemned', 'I am under Your wrath', 'I am dead in sin', 'I am Your enemy', "
        f"'my mouth is stopped', 'there is no fear of God before my eyes'."
    )
    parts.append(f"12. A final line beginning '{w['close']}' with a one-line charge imperative (not Helm/Rudder/Course Set). "
                 "PJG-1109-EAR1: the charge OPENS with the directive verb (command first, ground second), never a description "
                 "(bad: 'Christ dwells in Maria too. Speak well of her'; good: 'Speak well of Maria ... Christ dwells in her too.'). The first word is an imperative verb (never a pronoun, article, name, 'When', 'Your', 'Freedom', 'Grace'). PJG-1116-EAR3: the Watch Charge names the ONE action (the do-it-yourself Personal Application bullet). Never write 'not a looser one' (heard as 'loser'); say e.g. 'a willing subject, not a lawless one'. "
                 "Never write 'God's energy' / 'Your energy' / 'His energy' anywhere; say His working / His power.")
    if w["extra"]:
        extra = (w["extra"]
                 .replace("{MD}", f"{month} {daynum}")
                 .replace("{GIDEON_AGE}", str(g_age))
                 .replace("{BOAZ_AGE}", str(b_age))
                 .replace("{SHILOH_AGE}", str(s_age)))
        parts.append("\nWATCH-SPECIFIC: " + extra)
    parts.append("\n" + VOICE)
    parts.append("\nWrite ORIGINAL prose for THIS passage. Do not reuse phrasing from any prior reading. Begin now with the header line.")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]


def call_llm(messages, model, port, max_tokens=4000, temperature=0.6, timeout=420):
    payload = {"model": model, "messages": messages, "temperature": temperature,
               "max_tokens": max_tokens, "stream": False}
    req = urllib.request.Request(
        f"http://localhost:{port}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def clean_watch(text, header):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = text.strip()
    text = re.sub(r"^```(?:markdown|md)?\s*\n", "", text)
    text = re.sub(r"\n```\s*$", "", text)
    # trim anything before the header emoji line
    idx = text.find(header[:6])
    if idx > 0:
        text = text[idx:]
    return text.strip()


def normalize_prayer_header(body, prayer_label):
    """The local model is sloppy with the prayer-header emoji; force the
    canonical label on the short 'Prayer' header line nearest above 'Amen'."""
    lines = body.split("\n")
    amen_i = next((i for i, l in enumerate(lines) if l.strip().startswith("Amen")), None)
    if amen_i is None:
        return body
    for i in range(amen_i, -1, -1):
        s = lines[i].strip()
        if "Prayer" in s and len(s) < 40:
            lines[i] = prayer_label
            break
    return "\n".join(lines)


def enforce_canonical_scripture(body, ref):
    """Replace the model's Scripture block with the canonical text of `ref`.

    PJG-0915-WIS5 (2026-09-15). The Principal asked how a block labeled
    "Proverbs 15" came to carry Job 19, Job 42, Numbers 23, Isaiah 52 and
    Exodus 20:12. Answer: this generator asked the model to RECITE the passage
    from memory. Prompt item 4 already says "The scripture text of {ref} ONLY
    ... Do NOT import unlabeled verses from any other chapter" — and the model
    imported them anyway, because an instruction is not a constraint. A model
    reproducing a chapter it only approximately knows paraphrases it and
    amplifies with thematically related verses.

    The canonical text has been in this repo the whole time under
    docs/assets/chapters/. The Scripture field is now pasted from it rather
    than generated, so the model cannot author Scripture at all. It still
    writes Context, Reflection, Application and Prayer, where cross-references
    belong. check_passage_containment.py stays as defense in depth.
    """
    try:
        sys.path.insert(0, str(REPO / "scripts"))
        from repair_passage_block import repair_text
    except Exception as e:  # pragma: no cover - never block generation silently
        print(f"WARN: canonical scripture unavailable ({e}); model text kept", file=sys.stderr)
        return body
    res = repair_text(body, ref)
    if not res:
        print(f"WARN: could not resolve canonical text for {ref!r}; model text kept",
              file=sys.stderr)
        return body
    new_body, old_n, new_n = res
    if old_n != new_n:
        print(f"   scripture: {ref} model {old_n} lines -> {new_n} canonical verses")
    return new_body


# PJG-1109-HIST1: the Third Watch must carry the history block. Scoped to dates
# on/after the gate so older days authored without it do not start failing.
HIST_BLOCK_MARK = "🦅 This Day in American History —"
HIST_GATE_FROM = date(2026, 11, 10)


def third_watch_missing_history(text, on_date):
    return on_date is not None and on_date >= HIST_GATE_FROM and HIST_BLOCK_MARK not in text


def watch_valid(text, w, on_date=None):
    if w["key"] == "third" and third_watch_missing_history(text, on_date):
        print("  ⚠ third watch lacks '🦅 This Day in American History —' (PJG-1109-HIST1)", flush=True)
        return False
    # Reject obvious instruction-text leaks so the watch retries instead of
    # shipping the prompt skeleton as content (e.g. "A one-sentence intro").
    leaks = ["A one-sentence intro", "do NOT echo", "write the actual sentence",
             "EXACT SECTION ORDER", "VOICE LOCKS", "{TRAIT}", "{same trait}"]
    if any(lk in text for lk in leaks):
        return False
    # Principal 2026-11-28: do not invent fear of the news or make the wife the
    # man's confessional accountability partner. These exact failure patterns
    # retry rather than entering the authored corpus.
    pastoral_bans = [
        r"(?i)news.{0,40}(?:frightens|terrifies|scares|makes (?:me|you) afraid)",
        r"(?i)confess (?:every|all|your|my) (?:hidden )?(?:sin|temptation|failure)s? to (?:Maria|your wife|my wife)",
        r"(?i)(?:Maria|your wife|my wife).{0,50}(?:accountability partner|hold (?:me|you) accountable)",
    ]
    if any(re.search(p, text) for p in pastoral_bans):
        print("  ⚠ pastoral-language gate: invented fear or wife-as-accountability pattern", flush=True)
        return False
    # PJG-0021: retry stock reflection openings before they enter authored content.
    # Sight-integral exceptions are judged in editorial QA; the generator should
    # not treat the old formula as a default under any watch.
    if re.search(r"(?im)^\s*(?:Adam,\s*)?Brother,\s+look(?:\s+(?:at|to|closely))?\b", text):
        return False
    # PJG-1121-AUD1: the role title already supplies the station. These fixed
    # formulas became boilerplate and, in Citizen, produced "stand firm" twice.
    if w["key"] == "second" and re.search(
        r"(?im)^\s*Brother,\s+(?:take up the charge|stand firm)\b", text
    ):
        return False
    if w["key"] == "third" and re.search(
        r"(?im)^\s*Brother,\s+stand firm\s*:\s*stand firm\b", text
    ):
        return False
    if w["key"] in WATCH_HEADER_GLYPHS and on_date:
        candidate_stem = intro_stem(watch_intro(text, w["key"]))
        recent_stems = {
            intro_stem(intro) for intro in recent_watch_openings(w["key"], on_date)
        }
        if candidate_stem and candidate_stem in recent_stems:
            return False
    # PJG-0821-FAT1: Second Watch is father-ABOUT-children, never a letter to them.
    if w["key"] == "second" and re.search(r"Dear Gideon|listen closely to your father", text, re.I):
        return False
    # PJG-0824-PEACE1: reflections are you/your; prayer stays I/me; no Marvel Avenger; no extra the.
    if re.search(r"O the LORD", text):
        return False
    if re.search(r"\bthe Avenger\b", text):
        return False
    if w["key"] == "peace" and "Reflection for a Man of God" not in text:
        return False
    refl_m = re.search(r"Reflection[^\n]*\n([\s\S]*?)(?=\n🙏|\nPrayer|\n⛏️|\nPersonal Application)", text)
    if refl_m:
        refl = refl_m.group(1)
        if re.search(r"(?m)^\s*(?:As a [A-Z0-9²³\.].*?,\s*)?(?:brother,\s*)?\bI\b", refl):
            return False
        if re.search(r"\bI find my\b|\bupon me\b|\bMy headship\b|\bI teach\b|\bI stand\b|\bI serve\b", refl):
            return False
        if re.search(r"\bthe avenger\b", refl, re.I):
            return False
    if w["key"] == "second" and re.search(r"Through Christ our Savior", text):
        return False
    # PJG-1116-EAR3 (16:18 refinement): Personal Application = ONE self action,
    # a 'Pray: ' line, and at most ONE 'Delegate: ' bullet.
    if w["key"] != "peace":
        pa_m = re.search(r"Personal Application[^\n]*\n([\s\S]*?)(?=\n\s*\n|\n[^\s•\-*P]|\Z)", text)
        if pa_m:
            lines = [l.strip() for l in pa_m.group(1).splitlines() if l.strip()]
            bullets = [re.sub(r"^[•\-*]\s*", "", l) for l in lines if re.match(r"^[•\-*]\s", l)]
            delegates = [b for b in bullets if b.startswith("Delegate:")]
            selfs = [b for b in bullets if not b.startswith(("Delegate:", "Pray:"))]
            prayers = [l for l in lines if re.match(r"^(?:[•\-*]\s*)?Pray:", l)]
            if len(delegates) > 1 or len(selfs) != 1 or len(prayers) < 1:
                return False
    # PJG-0810-PRAYSWEEP1 hard bans — refuse before file write.
    ban_res = [
        r"my Lord Jesus Christ",
        r"my Lord and Commander",
        r"Brother Adam",
        r"\bHelm Command\b",
        r"\bRudder Steer\b",
        r"\bCourse Set\b",
        r"Prayer from the (?:Stateroom|Wardroom|Bridge)",
        r"As the head of your home,\s*Maria",
        r"\b(?:God's|Your|His|divine) energy\b",  # PJG-1109-EAR1
        r"\bnot a looser one\b",  # PJG-1116-EAR3 (heard as "loser")
    ]
    # Principal 2026-11-13: confess in the true tense (prayer section only, fail closed).
    _pt = re.search(r"🙏[^\n]*\n([\s\S]*?)(?=\n🛡️|\n⚓|\Z)", text)
    if _pt:
        for _rx in (r"\bI (?:stand|am) (?:guilty|condemned|under (?:Your )?wrath|dead in)\b",
                    r"there is no fear of God before my eyes",
                    r"\bI am (?:Your )?enemy\b",
                    r"\bmy mouth (?:is )?stopped\b"):
            if re.search(_rx, _pt.group(1), re.I):
                return False
    # PJG-1109-EAR1: Watch Charge must open with a directive, not a description.
    # PJG-1116-EAR3: shared gate — first word must be an imperative verb; phrase bans ("not a looser one").
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from check_watch_charge import check_text as _charge_check
        if _charge_check(text):
            return False
    except ImportError:
        ch_m = re.search(r"Watch Charge:\s*(\S+)", text)
        if ch_m and ch_m.group(1).lower().strip(",.") in {"christ","god","the","he","his","this","there","it","your","you","we","a","an","our"}:
            return False
    for pat in ban_res:
        if re.search(pat, text, re.I):
            return False
    # Prayer person: corporate subject banned (fail closed).
    pray_m = re.search(r"🙏[^\n]*\n([\s\S]*?)(?=\n🛡️|\n⚓|\Z)", text)
    if pray_m:
        pray = pray_m.group(1)
        if re.search(r"\b(we thank|we ask|we pray|Grant us|give this father)\b", pray, re.I):
            return False
        # PJG-0910-PEACE1 — the narrow list above missed the 2026-09-10 Peace
        # prayer, which opened "Grant me" and then slid into "our wives and
        # children ... convict us ... where we have failed". Any first-person
        # plural as the praying subject now fails closed.
        #
        # "our" inside a divine title ("Christ our King") is the mandated
        # close, not a corporate pray-er, so those phrases are removed before
        # the test — otherwise this gate would reject every correct prayer.
        subject_test = re.sub(
            r"\bour\s+(?:Lord|God|King|Christ|Jesus|Savior|Saviour|Redeemer|"
            r"Father|Shepherd|Master|Rock|Refuge|Judge|Maker|Creator)\b",
            "",
            pray,
            flags=re.I,
        )
        if re.search(r"\b(?:we|us|our|ours)\b", subject_test, re.I):
            return False
        # Number must agree. "my heart and minds" shipped on 2026-09-30.
        if re.search(r"heart and minds|hearts and mind|my hearts\b|strengthen us to lead my", pray, re.I):
            return False
        if re.search(r"\bBrother Adam\b|\bAdam,", pray):
            return False
    # Apps cap 3 (peace has none)
    if w["key"] != "peace":
        apps = re.findall(r"^[•\-]\s+\S", text, re.M)
        if len(apps) > 3:
            return False
    return (w["header"][:6] in text
            and "📖 Scripture" in text
            and re.search(r"\bSpirit\b", text.split("🙏", 1)[-1]) is not None
            and not re.search(r"\b(?:activate|tap into|channel)\b", text.split("🙏", 1)[-1], re.I)
            and "Amen." in text
            and ("🛡️ Watch Charge:" in text or "Watch Charge:" in text)
            and "Yahweh" not in text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--model", default="qwen3.6-35b-a3b")
    ap.add_argument("--port", default="1235")
    ap.add_argument(
        "--watch",
        choices=[w["key"] for w in WATCHES],
        help="Regenerate ONLY this watch and splice it into the existing file, "
             "leaving every other watch byte-identical. Used for lock remediation "
             "(PJG-0826-HAPPY1 first, PJG-0909-FAT2 second) so a fix to one watch "
             "cannot silently rewrite prose that has already been QA'd.",
    )
    args = ap.parse_args()

    passages = json.loads(PASSAGES.read_text())
    if args.date not in passages:
        sys.exit(f"no passages for {args.date}")
    d = passages[args.date]
    dt = date.fromisoformat(args.date)
    month, daynum, weekday = MONTHS[dt.month], dt.day, dt.strftime("%A")

    header = (f"MOOP's 2026 Daily Bible Readings\n\n"
              f"{weekday}, {month} {daynum}, 2026\n")

    # --watch: regenerate one watch and splice, leaving the rest untouched.
    if args.watch:
        dest = READINGS / f"{args.date}.md"
        if not dest.exists():
            sys.exit(f"  ABORT: {dest.name} does not exist; --watch splices into an existing day")
        w = next(x for x in WATCHES if x["key"] == args.watch)
        ref = d[w["passage"]]
        print(f"[{args.date}] regenerating ONLY {w['key']} via {args.model} :{args.port}", flush=True)
        body = None
        for attempt in range(1, 4):
            try:
                raw = call_llm(build_watch_messages(w, ref, month, daynum, dt),
                               args.model, args.port)
            except (urllib.error.HTTPError, urllib.error.URLError) as e:
                print(f"  [{w['key']}] attempt {attempt} error: {e}", flush=True)
                continue
            cand = clean_watch(raw, w["header"])
            cand = normalize_prayer_header(cand, w["prayer"])
            cand = enforce_canonical_scripture(cand, ref)
            cand = enforce_watch_opening(cand, w["key"], dt)
            if watch_valid(cand, w, dt):
                body = cand
                print(f"  ✓ {w['key']} ({len(cand):,} chars, attempt {attempt})", flush=True)
                break
            print(f"  ⚠ {w['key']} attempt {attempt} invalid, retrying", flush=True)
        if body is None:
            sys.exit(f"  ABORT: {w['key']} failed after 3 attempts — file untouched")

        orig = dest.read_text()
        glyph = w["header"][:1]
        parts = re.split(r"\n(?=🌅|🕖|🕚|🕒|🌙)", orig)
        hit = [i for i, s in enumerate(parts) if s.startswith(glyph)]
        if len(hit) != 1:
            sys.exit(f"  ABORT: expected exactly one {glyph} section, found {len(hit)} — file untouched")
        before = parts[hit[0]]
        parts[hit[0]] = body if body.endswith("\n") else body + "\n"
        out = parts[0]
        for s in parts[1:]:
            if not out.endswith("\n"):
                out += "\n"
            out += "\n" + s.lstrip("\n") if not s.startswith("\n") else s
        dest.write_text(out)
        print(f"  ✓ spliced {w['key']} into {dest.name}: "
              f"{len(before):,} -> {len(parts[hit[0]]):,} chars; other watches untouched")
        return

    sections = [header.rstrip()]
    print(f"[{args.date}] generating watch-by-watch via {args.model} :{args.port}", flush=True)
    for w in WATCHES:
        ref = d[w["passage"]]
        ok = False
        for attempt in range(1, 4):
            try:
                raw = call_llm(build_watch_messages(w, ref, month, daynum, dt),
                               args.model, args.port)
            except (urllib.error.HTTPError, urllib.error.URLError) as e:
                print(f"  [{w['key']}] attempt {attempt} error: {e}", flush=True)
                continue
            body = clean_watch(raw, w["header"])
            body = normalize_prayer_header(body, w["prayer"])
            body = enforce_canonical_scripture(body, ref)
            body = enforce_watch_opening(body, w["key"], dt)
            if watch_valid(body, w, dt):
                sections.append(body)
                print(f"  ✓ {w['key']} ({len(body):,} chars, attempt {attempt})", flush=True)
                ok = True
                break
            print(f"  ⚠ {w['key']} attempt {attempt} invalid, retrying", flush=True)
        if not ok:
            sys.exit(f"  ABORT: {w['key']} failed after 3 attempts — file not written")

    out = ("\n\n" + SEP + "\n\n").join(sections) + "\n"
    third_sec = next((s for s in sections if s.lstrip().startswith("🕒")), "")
    if third_watch_missing_history(third_sec, dt):
        sys.exit("  ABORT: third watch lacks '🦅 This Day in American History —' "
                 "(PJG-1109-HIST1) — file not written")
    dest = READINGS / f"{args.date}.md"
    dest.write_text(out)

    wh = sum(out.count(h["header"][:6]) for h in WATCHES)
    tri = sum(1 for sec in sections if re.search(r"\bSpirit\b", sec.split("🙏", 1)[-1]))
    print(f"  ✓ wrote {dest.name}: {out.count(chr(10))+1} lines, {len(out):,} chars; "
          f"watch_headers={wh}/5 trinity={tri}/5 LORD={out.count('LORD')}")
    if wh < 5 or tri < 5:
        print("  ⚠ FINAL CHECK FAILED")
        sys.exit(2)


if __name__ == "__main__":
    main()
