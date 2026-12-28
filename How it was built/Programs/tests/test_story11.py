"""Tests for story 11 (final test runner) with made-up questions and a pretend model.
No real final question is used or looked for."""
import csv
import tempfile
import unittest
from pathlib import Path

import final_test

PROJECT = Path(__file__).resolve().parent.parent


class FinalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.file = self.tmp / "made-up.csv"
        self.file.write_text("final_no,base_pair,duty,question,approved_answer,key_facts,model_answer,owner_mark\n"
                             "X01,PEP-02,Politically exposed persons (PEPs),Made-up wording about PEP roles?,,,,\n"
                             "X02,,,What is the weather?,\"An answer, with a comma.\",a; b,,\n", encoding="utf-8")
        self.reply = lambda q: ("I only cover...", "off topic") if "weather" in q else ("Some answer.", "on topic")

    def test_sheet_has_answers_side_by_side_and_no_marks(self):
        out = final_test.run(self.file, self.reply, 2, "test", final=self.tmp / "final")
        rows = list(csv.DictReader(open(self.tmp / "final" / "final-answers.csv", encoding="utf-8-sig")))
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["approved_answer"].startswith("Examples include heads of state"))
        self.assertEqual(rows[1]["topic_check"], "off topic")
        self.assertTrue(all(r["owner_mark"] == "" for r in rows))     # marked later, not by the program
        self.assertEqual(rows[1]["approved_answer"], "An answer, with a comma.")
        self.assertEqual(rows[0]["final_no"], "X01")
        self.assertEqual(list(rows[0])[:8], ["final_no", "base_pair", "duty", "question", "approved_answer",
                                             "key_facts", "model_answer", "owner_mark"])
        self.assertEqual(len(out), 2)
        exact = list(csv.reader(open(self.tmp / "final" / "final-set-v1-answers.csv", encoding="utf-8")))
        self.assertEqual(exact[0], ["final_no", "base_pair", "duty", "question", "approved_answer",
                                    "key_facts", "model_answer", "owner_mark"])
        self.assertEqual(exact[1][6], "Some answer.")

    def test_runs_only_once(self):
        final_test.run(self.file, self.reply, 2, "test", final=self.tmp / "final")
        with self.assertRaises(SystemExit):
            final_test.run(self.file, self.reply, 2, "test", final=self.tmp / "final")

    def test_no_final_set_in_the_build_folders(self):     # UK-QA-04
        found = [p for p in PROJECT.parent.rglob("*") if "final" in p.name.lower() and p.suffix in (".csv", ".xlsx")
                 and ".venv" not in p.parts and p.parent.name != "final"]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
