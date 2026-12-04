import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_reading_index import split_watches, strip_version_comment


PEACE_MD = """🌅 0600 Morning Wisdom

Some wisdom text here.

🌙 2100 Evening Peace

The day's labor yields to the quiet watch of the Lord.

📖 Scripture — Isaiah 1

Text of the passage.

🙏 Prayer

In the name of Christ our King, I pray. Amen.

🕊️ Rest in This: Lie down in peace.
<!-- version: {"label": "MOOP v1.0", "status": "moop_v1", "reviewed_by": "Adam"} -->
"""


class VersionCommentStripTest(unittest.TestCase):
    def test_strip_version_comment_removes_trailing_html_comment(self):
        text = "Rest in This: Lie down in peace.\n<!-- version: {\"label\": \"MOOP v1.0\"} -->\n"
        stripped = strip_version_comment(text)
        self.assertNotIn("<!-- version:", stripped)
        self.assertIn("Lie down in peace.", stripped)

    def test_strip_version_comment_noop_when_absent(self):
        text = "Rest in This: Lie down in peace."
        self.assertEqual(strip_version_comment(text), text)

    def test_split_watches_peace_text_excludes_version_comment(self):
        watches = split_watches(PEACE_MD)
        self.assertIn("peace", watches)
        self.assertNotIn("<!-- version:", watches["peace"])
        self.assertIn("Rest in This: Lie down in peace.", watches["peace"])

    def test_split_watches_other_watches_unaffected(self):
        watches = split_watches(PEACE_MD)
        self.assertIn("wisdom", watches)
        self.assertNotIn("<!-- version:", watches["wisdom"])
        self.assertIn("Some wisdom text here.", watches["wisdom"])


if __name__ == "__main__":
    unittest.main()
