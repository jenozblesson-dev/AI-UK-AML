"""Tests for story 6: the practice stage and answering, with a tiny model."""
import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import settings as settings_module
import word_pieces

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "PyTorch is not installed")
class Story6(unittest.TestCase):
    def setUp(self):
        import answering
        import model
        import train_practice
        self.answering, self.model, self.train = answering, model, train_practice
        self.tmp = Path(tempfile.mkdtemp())
        practice = train_practice.PRACTICE
        rows = list(csv.DictReader(open(practice, encoding="utf-8")))[:80]
        small = self.tmp / "practice.csv"
        with open(small, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        text = "".join(f"Question: {r['question']}\nAnswer: {r['answer']}\n" for r in rows)
        self.list_file = self.tmp / "word-pieces.json"
        self.list_file.write_text(json.dumps(word_pieces.build(text, 300)))
        s = copy.deepcopy(settings_module.load_settings())
        s["word_pieces"] = 300
        s["model"].update(layers=2, width=32, attention_heads=4, context_pieces=160)
        s["parameter_limits"] = {"lowest": 1, "highest": 10**9}
        s["stage_2_practice"].update(max_steps=20, warmup_steps=2, batch_size=8)
        s["save_every_steps"] = 10
        self.settings = s
        self.wp = word_pieces.WordPieces.load(self.list_file)
        start = self.tmp / "stage1.pt"
        torch.save({"model": model.UKAMLModel.from_settings(s, len(self.wp)).state_dict()}, start)
        self.start = start
        self.patches = [mock.patch.object(train_practice, "PRACTICE", small),
                        mock.patch.object(train_practice, "LIST_FILE", self.list_file)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_only_the_answer_is_marked(self):
        q = self.wp.encode(self.answering.prompt("What is CDD?"))
        a = self.wp.encode(" Checks.") + [self.wp.end_number]
        x, y = self.train.make_batch([(q + a, len(q))], "cpu")
        self.assertTrue((y[0, :len(q) - 1] == -1).all())
        self.assertEqual(y[0, len(q) - 1:].tolist(), a)

    def test_practice_stage_saves_and_answers(self):
        with mock.patch("builtins.print"):
            self.assertEqual(self.train.main(self.settings, start_from=self.start, runs=self.tmp / "runs"), 0)
        run = self.tmp / "runs" / "round-1"
        rows = list(csv.DictReader(open(run / "practice-progress.csv")))
        self.assertEqual([r["step"] for r in rows], ["10", "20"])
        record = json.loads((run / "practice-run-record.json").read_text())
        self.assertEqual(record["held_back_lines"], 10)          # P8 of 10 pairs
        for item in record["example_answers"]:
            self.assertLessEqual(len(item["answer"]), 300)

    def test_finish_after_a_stop_by_hand(self):
        with mock.patch("builtins.print"):
            self.train.main(self.settings, start_from=self.start, runs=self.tmp / "runs")
            self.train.main(self.settings, start_from=self.start, runs=self.tmp / "runs",
                            finish_reason="stopped by hand: held-back loss no longer improving")
        run = self.tmp / "runs" / "round-1"
        rows = list(csv.DictReader(open(run / "practice-progress.csv")))
        self.assertEqual([r["step"] for r in rows], ["10", "20"])
        record = json.loads((run / "practice-run-record.json").read_text())
        self.assertEqual(record["stop_reason"], "stopped by hand: held-back loss no longer improving")

    def test_a_fourth_round_is_refused(self):
        with self.assertRaises(SystemExit) as stop:
            self.train.main(self.settings, round_number=4, start_from=self.start, runs=self.tmp / "runs")
        self.assertIn("at most 3 rounds", str(stop.exception))

    def test_same_question_same_answer_and_short(self):
        m = self.model.UKAMLModel.from_settings(self.settings, len(self.wp))
        m.eval()
        first = self.answering.answer(m, self.wp, "What is customer due diligence?")
        self.assertEqual(first, self.answering.answer(m, self.wp, "What is customer due diligence?"))
        self.assertLessEqual(len(first), 300)


if __name__ == "__main__":
    unittest.main()
