"""Tests for story 3 (cleaning and size report), with small made-up raw files."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import clean

LEG_PAGE = """<html><head><title>T</title><script>var x=1;</script></head><body>
<div id="header"><a>Skip to main content</a><ul><li>Home</li></ul></div>
<div id="viewLegSnippet"><h4><span class="LegChangeDelimiter">[</span><a class="LegCommentaryLink">F1</a>
<span>17A</span></h4><p><span>(a)</span>identify the customer;<span class="LegExtentRestriction">U.K.</span></p>
<div class="LegAnnotations"><p>Textual Amendments</p><p>F1 Words inserted by S.I. 2019/1511</p></div></div>
<div id="footer">Back to top</div></body></html>"""


class Story3(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        raw = self.tmp / "raw"
        (raw / "S1").mkdir(parents=True)
        (raw / "S1" / "page.htm").write_text(LEG_PAGE, encoding="utf-8")
        (raw / "S3").mkdir()
        (raw / "S3" / "manual.json").write_text("{}", encoding="utf-8")
        (raw / "S3" / "amlg1100.json").write_text(json.dumps(
            {"title": "Introduction", "details": {"body": "<p>Hello&nbsp;<strong>world</strong>\nagain</p><nav>Menu</nav>"}}))
        self.sources = self.tmp / "sources.json"
        self.sources.write_text(json.dumps({"sources": [
            {"id": "S1", "role": "answers"}, {"id": "S3", "role": "answers"}, {"id": "R9", "role": "reading only"}]}))
        self.patches = [mock.patch.object(clean, n, v) for n, v in (
            ("RAW", raw), ("CLEAN", self.tmp / "clean"), ("REPORT", self.tmp / "size-report.md"),
            ("QUESTIONS", self.tmp / "questions.md"), ("SOURCES", self.sources))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_page_code_menus_and_markers_are_removed(self):
        clean.main()
        text = (self.tmp / "clean" / "S1.txt").read_text()
        self.assertIn("17A", text)
        self.assertIn("(a) identify the customer;", text)
        for gone in ("Skip to main content", "var x", "F1", "[", "U.K.", "Textual Amendments", "Back to top", "Home"):
            self.assertNotIn(gone, text)

    def test_gov_uk_page_keeps_title_and_body_only(self):
        clean.main()
        self.assertEqual((self.tmp / "clean" / "S3.txt").read_text(), "Introduction\nHello world again\n")

    def test_cleaning_twice_gives_identical_files(self):
        clean.main()
        first = {p.name: p.read_bytes() for p in (self.tmp / "clean").iterdir()}
        clean.main()
        second = {p.name: p.read_bytes() for p in (self.tmp / "clean").iterdir()}
        self.assertEqual(first, second)

    def test_report_has_every_source_and_missing_ones_are_named(self):
        clean.main()
        report = (self.tmp / "size-report.md").read_text()
        for sid in ("S1", "S3", "R9"):
            self.assertIn(f"| {sid} |", report)
        self.assertIn("Not downloaded yet: R9", report)

    def test_small_total_stops_and_asks(self):
        self.assertEqual(clean.main(), 1)
        self.assertIn("under the 1,500,000", (self.tmp / "questions.md").read_text())

    def test_large_total_goes_on(self):
        with mock.patch.object(clean, "SMALLEST_TOTAL", 10):
            self.assertEqual(clean.main(), 0)
        self.assertFalse((self.tmp / "questions.md").exists())


if __name__ == "__main__":
    unittest.main()
