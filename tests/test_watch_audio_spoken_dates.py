#!/usr/bin/env python3
"""Regression tests for narration-only calendar-date rendering."""

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "generate_watch_audio", ROOT / "bin" / "generate-watch-audio.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SpokenDateTests(unittest.TestCase):
    def test_calendar_day_is_spoken_as_ordinal(self):
        source = "This Day in American History — December 2"
        self.assertEqual(
            MODULE.apply_spoken_dates(source),
            "This Day in American History — December second",
        )

    def test_double_digit_days_and_existing_suffixes_are_normalized(self):
        source = "November 21, December 23rd, and January 31"
        self.assertEqual(
            MODULE.apply_spoken_dates(source),
            "November twenty-first, December twenty-third, and January thirty-first",
        )

    def test_years_and_non_date_numbers_are_unchanged(self):
        source = "On December 2, 1823, Route 3 remained open for 23 miles."
        self.assertEqual(
            MODULE.apply_spoken_dates(source),
            "On December second, 1823, Route 3 remained open for 23 miles.",
        )

    def test_full_audio_lexicon_applies_date_normalization(self):
        self.assertIn(
            "December second",
            MODULE.apply_lexicon("On December 2, we remember."),
        )


if __name__ == "__main__":
    unittest.main()
