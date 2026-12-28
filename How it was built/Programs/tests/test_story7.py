"""Tests for story 7 (marking) and the topic check, with a tiny untrained model."""
import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import settings as settings_module
import topic
import word_pieces

try:
    import torch
except ImportError:
    torch = None


class TopicAndMarking(unittest.TestCase):
    def setUp(self):
        self.wp = word_pieces.WordPieces(word_pieces.build("When is enhanced due diligence needed? What is the weather today? x" * 3, 80))
        self.check = topic.TopicCheck(["enhanced", "diligence", "training"], self.wp)

    def test_off_topic_gets_fixed_reply(self):
        self.assertEqual(self.check.first_reply("What is the weather today?"), (topic.FIXED_REPLY, "off topic"))

    def test_on_topic_goes_to_model(self):
        self.assertEqual(self.check.first_reply("When is enhanced due diligence needed?"), (None, "on topic"))

    def test_empty_long_and_unknown(self):
        self.assertEqual(self.check.first_reply("  ")[0], "Please type a question.")
        self.assertEqual(self.check.first_reply("w" * 201)[1], "too long")
        self.assertEqual(self.check.first_reply("€ diligence")[1], "unknown characters")

    def test_key_fact_marking(self):
        import check_round
        self.assertTrue(check_round.is_right("Records are kept for Five Years.", "five years"))
        self.assertFalse(check_round.is_right("Records are kept.", "five years; records"))

    def test_word_list_comes_from_practice_questions(self):
        words = topic.build_word_list()
        self.assertIn("diligence", words)
        self.assertNotIn("what", words)


@unittest.skipIf(torch is None, "PyTorch is not installed")
class MarkingRun(unittest.TestCase):
    def test_round_files_are_written(self):
        import check_round
        import model
        tmp = Path(tempfile.mkdtemp())
        rows = list(csv.DictReader(open(check_round.CHECK, encoding="utf-8")))[:6]
        small = tmp / "check.csv"
        with open(small, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        text = "".join(f"Question: {r['question']}\nAnswer: {r['answer']}\n" for r in rows) + topic.FIXED_REPLY
        list_file = tmp / "wp.json"
        list_file.write_text(json.dumps(word_pieces.build(text, 200)))
        words = tmp / "topic.json"
        words.write_text(json.dumps({"words": ["diligence"]}))
        s = copy.deepcopy(settings_module.load_settings())
        s["word_pieces"] = 200
        s["model"].update(layers=1, width=16, attention_heads=2, context_pieces=200)
        run = tmp / "runs" / "round-1"
        run.mkdir(parents=True)
        wp = word_pieces.WordPieces.load(list_file)
        torch.save({"model": model.UKAMLModel.from_settings(s, len(wp)).state_dict()}, run / "best.pt")
        with mock.patch.object(check_round, "CHECK", small), mock.patch.object(check_round, "LIST_FILE", list_file), \
             mock.patch.object(topic, "WORDS_FILE", words), \
             mock.patch.object(topic.TopicCheck, "load", classmethod(lambda cls, wp, path=words: cls(["diligence"], wp))):
            summary = check_round.mark(1, runs=tmp / "runs", settings=s)
        self.assertEqual(summary["total"], 6)
        results = list(csv.reader(open(run / "check-results.csv", encoding="utf-8")))
        self.assertEqual(results[-1], ["score", "total", f"{summary['right']} of 6"])
        self.assertIn("wrong", (run / "mistakes.md").read_text())
        self.assertGreater(summary["fixed_replies"], 0)      # questions without "diligence" got the fixed reply


if __name__ == "__main__":
    unittest.main()
