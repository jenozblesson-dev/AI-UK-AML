"""Tests for story 2 (download). They use a pretend internet, so they need no connection."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import download


class PretendWeb:
    """Answers like the real sites. 'busy' says how many times an address answers 202 first."""
    def __init__(self, busy=None, broken=()):
        self.busy = dict(busy or {})
        self.broken = set(broken)
        self.asked = []

    def __call__(self, url):
        self.asked.append(url)
        if url in self.broken:
            return 202, b""
        if self.busy.get(url, 0) > 0:
            self.busy[url] -= 1
            return 202, b""
        if url.endswith("supervised-businesses"):
            return 200, json.dumps({"details": {"child_section_groups": [
                {"title": "Part 1 - Guidance For All Sectors", "child_sections": [
                    {"section_id": "AMLG1100", "base_path": "/hmrc-internal-manuals/x/amlg1100"}]},
                {"title": "Part 2 - Sector Specific Guidance", "child_sections": [
                    {"section_id": "AMLG2000", "base_path": "/hmrc-internal-manuals/x/amlg2000"}]}]}}).encode()
        if "/government/publications/" in url and url.count("/") < 8:
            return 200, json.dumps({"details": {"attachments": [
                {"url": "https://assets.publishing.service.gov.uk/media/1/report.pdf"},
                {"url": "/government/publications/a/b-guidance"}]}}).encode()
        return 200, ("text of " + url).encode()


class Story2(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(download, "RAW", self.tmp / "raw"),
                        mock.patch.object(download, "LOG", self.tmp / "download-log.csv"),
                        mock.patch.object(download, "CREDITS", self.tmp / "CREDITS.md")]
        for p in self.patches:
            p.start()
        self.sleeps = []
        self.settings = json.loads(download.SOURCES.read_text())

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def fetcher(self, web):
        return download.Fetcher(opener=web, sleep=self.sleeps.append, say=lambda *_: None)

    def test_only_sources_in_the_file_are_fetched(self):
        web = PretendWeb()
        self.assertEqual(download.main(self.fetcher(web)), 0)
        allowed = {s["url"] for s in self.settings["sources"]}
        for url in web.asked:
            self.assertTrue(url in allowed or url.startswith(("https://www.gov.uk/api/content/",
                            "https://assets.publishing.service.gov.uk/")), url)

    def test_parts_are_kept_apart(self):
        download.main(self.fetcher(PretendWeb()))
        self.assertTrue((self.tmp / "raw" / "S3" / "amlg1100.json").exists())
        self.assertFalse((self.tmp / "raw" / "S3" / "amlg2000.json").exists())
        self.assertTrue((self.tmp / "raw" / "S3-sectors" / "amlg2000.json").exists())

    def test_two_busy_answers_then_text_is_saved_with_two_waits(self):
        s2 = next(s for s in self.settings["sources"] if s["id"] == "S2")["url"]
        download.main(self.fetcher(PretendWeb(busy={s2: 2})))
        rows = list(csv.DictReader(open(self.tmp / "download-log.csv")))
        line = next(r for r in rows if r["source"] == "S2")
        self.assertEqual(line["waits"], "2")
        self.assertEqual(self.sleeps.count(30), 2)
        self.assertEqual((self.tmp / "raw" / "S2" / "page.htm").read_bytes(), ("text of " + s2).encode())

    def test_polite_pause_between_requests(self):
        download.main(self.fetcher(PretendWeb()))
        self.assertTrue(all(s >= 1 for s in self.sleeps))
        self.assertGreater(self.sleeps.count(download.PAUSE_SECONDS), 5)

    def test_gives_up_after_ten_tries_and_names_the_source(self):
        s1 = next(s for s in self.settings["sources"] if s["id"] == "S1")["url"]
        web = PretendWeb(broken={s1})
        with mock.patch("builtins.print") as said:
            self.assertEqual(download.main(self.fetcher(web)), 1)
        self.assertEqual(web.asked.count(s1), 10)
        self.assertTrue(any("Source S1 still failed after 10 tries" in str(c) for c in said.call_args_list))

    def test_retry_later_source_is_skipped_and_tried_next_run(self):
        s2 = next(s for s in self.settings["sources"] if s["id"] == "S2")["url"]
        web = PretendWeb(broken={s2})
        with mock.patch("builtins.print"):
            self.assertEqual(download.main(self.fetcher(web)), 0)
        self.assertFalse(any((self.tmp / "raw" / "S2").iterdir()))
        self.assertTrue((self.tmp / "raw" / "R5").is_dir())
        rows = list(csv.DictReader(open(self.tmp / "download-log.csv")))
        self.assertTrue(any(r["source"] == "S2" and r["file"].startswith("(not downloaded") for r in rows))
        web2 = PretendWeb()
        with mock.patch("builtins.print"):
            download.main(self.fetcher(web2))
        self.assertEqual(web2.asked, [s2])       # only the missing source is asked for
        self.assertTrue((self.tmp / "raw" / "S2" / "page.htm").exists())

    def test_every_file_has_a_log_line_and_credits_list_every_source(self):
        download.main(self.fetcher(PretendWeb()))
        rows = [r for r in csv.DictReader(open(self.tmp / "download-log.csv")) if not r["file"].startswith("(")]
        saved = sorted(str(p.relative_to(self.tmp / "raw")).replace("\\", "/")
                       for p in (self.tmp / "raw").rglob("*") if p.is_file())
        self.assertEqual(sorted(r["file"] for r in rows), saved)
        credits = (self.tmp / "CREDITS.md").read_text()
        for s in self.settings["sources"]:
            self.assertIn(f"| {s['id']} |", credits)
        self.assertEqual(credits.count(self.settings["credit_line"]), 1)

    def test_files_are_saved_unchanged(self):
        download.main(self.fetcher(PretendWeb()))
        r1 = next(s for s in self.settings["sources"] if s["id"] == "R1")["url"]
        self.assertEqual((self.tmp / "raw" / "R1" / "page.htm").read_bytes(), ("text of " + r1).encode())


class SafeName(unittest.TestCase):
    def test_long_names_keep_their_ending(self):
        name = download.safe_name("National_Risk_Assessment_of_Money_Laundering_and_Terrorist_Financing_2025_FINAL.pdf")
        self.assertTrue(name.endswith(".pdf"))
        self.assertLessEqual(len(name), 80)


if __name__ == "__main__":
    unittest.main()
