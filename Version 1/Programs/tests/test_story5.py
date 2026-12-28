"""Tests for story 5 (set checks), on the real approved files and on made-up broken copies."""
import csv
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_sets

REAL_QA = check_sets.QUESTIONS_FOLDER


class Story5(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.qa = self.tmp / "qa"
        shutil.copytree(REAL_QA, self.qa, ignore=shutil.ignore_patterns("*.py", "*.md"))
        self.patches = [mock.patch.object(check_sets, n, v) for n, v in (
            ("PROJECT", self.tmp), ("QA", self.qa), ("PRACTICE", self.qa / "practice-set-v1.csv"),
            ("CHECK", self.qa / "check-set-v1.csv"), ("REPORT", self.tmp / "runs" / "set-checks.md"))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def change_first_check_row(self, **changes):
        path = self.qa / "check-set-v1.csv"
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        rows[0].update(changes)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    def test_approved_files_pass_and_counts_match(self):
        with mock.patch("builtins.print"):
            self.assertEqual(check_sets.main(), 0)
        report = (self.tmp / "runs" / "set-checks.md").read_text()
        self.assertIn("Practice questions: 1650. Check questions: 203.", report)
        self.assertIn("all checks passed", report)

    def test_long_answer_is_found(self):
        self.change_first_check_row(answer="x" * 301)
        with mock.patch("builtins.print"):
            self.assertEqual(check_sets.main(), 1)
        self.assertIn("over 300", (self.tmp / "runs" / "set-checks.md").read_text())

    def test_empty_field_is_found(self):
        self.change_first_check_row(key_facts="")
        with mock.patch("builtins.print"):
            self.assertEqual(check_sets.main(), 1)

    def test_overlap_is_found(self):
        practice = list(csv.DictReader(open(self.qa / "practice-set-v1.csv", encoding="utf-8")))
        self.change_first_check_row(question=practice[0]["question"])
        with mock.patch("builtins.print"):
            self.assertEqual(check_sets.main(), 1)
        self.assertIn("also in the practice set", (self.tmp / "runs" / "set-checks.md").read_text())

    def test_final_set_file_is_found(self):
        (self.tmp / "final-questions.csv").write_text("x")
        with mock.patch("builtins.print"):
            self.assertEqual(check_sets.main(), 1)


if __name__ == "__main__":
    unittest.main()
