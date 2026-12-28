"""Tests for story 4: word pieces, the model, and the reading stage (with a tiny model and tiny text)."""
import copy
import csv
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import settings as settings_module
import word_pieces

TEXT = ("A relevant person must apply customer due diligence measures when it establishes a business "
        "relationship. The relevant person must identify the customer and verify the customer's identity.\n"
        "Enhanced due diligence applies where the risk of money laundering is high (regulation 33), "
        "and Customer checks are odd.\n") * 30


class WordPieceList(unittest.TestCase):
    def test_same_text_gives_identical_list(self):
        self.assertEqual(json.dumps(word_pieces.build(TEXT, 120)), json.dumps(word_pieces.build(TEXT, 120)))

    def test_cut_and_put_back_gives_the_same_sentence(self):
        wp = word_pieces.WordPieces(word_pieces.build(TEXT, 150))
        for line in TEXT.splitlines()[:3] + ["  odd   spacing, (a) and 33.\n"]:
            self.assertEqual(wp.decode(wp.encode(line)), line)

    def test_common_words_become_single_pieces(self):
        wp = word_pieces.WordPieces(word_pieces.build(TEXT, 200))
        self.assertEqual(wp.show(" customer"), " customer")

    def test_unknown_character_is_reported(self):
        wp = word_pieces.WordPieces(word_pieces.build(TEXT, 120))
        self.assertEqual(wp.unknown_characters("What about €?"), ["?", "W", "€"])
        with self.assertRaises(ValueError):
            wp.encode("€")


class NothingReadyMade(unittest.TestCase):
    """UK-MOD-01: no downloaded model file and no line that loads a model from the internet."""
    def test_no_ready_made_model(self):
        project = Path(__file__).resolve().parent.parent
        banned = re.compile(r"from_pretrained|huggingface|hf_hub|transformers|tiktoken|ollama|openai|sentencepiece",
                            re.IGNORECASE)
        for path in project.glob("*.py"):
            self.assertIsNone(banned.search(path.read_text(encoding="utf-8")), path.name)
        own_model = project / "site" / "model.bin"     # written by export_site.py from the project's own model
        for ending in ("*.bin", "*.safetensors", "*.gguf", "*.onnx"):
            self.assertEqual([p for p in project.rglob(ending) if ".venv" not in p.parts and p != own_model], [], ending)


try:
    import torch
except ImportError:          # the tests below need PyTorch; they are skipped without it
    torch = None


@unittest.skipIf(torch is None, "PyTorch is not installed")
class ModelAndReading(unittest.TestCase):
    def setUp(self):
        import model
        import train_reading
        self.model, self.train = model, train_reading
        self.tmp = Path(tempfile.mkdtemp())
        clean = self.tmp / "clean"
        clean.mkdir()
        (clean / "S1.txt").write_text(TEXT, encoding="utf-8")
        list_file = self.tmp / "word-pieces.json"
        list_file.write_text(json.dumps(word_pieces.build(TEXT, 150)))
        self.patches = [mock.patch.object(train_reading, "CLEAN", clean),
                        mock.patch.object(train_reading, "LIST_FILE", list_file)]
        for p in self.patches:
            p.start()
        s = copy.deepcopy(settings_module.load_settings())
        s["word_pieces"] = 150
        s["model"].update(layers=2, width=32, attention_heads=4, context_pieces=16)
        s["parameter_limits"] = {"lowest": 1, "highest": 10**9}
        s["stage_1_reading"].update(max_steps=20, warmup_steps=2, check_batches=2, batch_size=4)
        s["save_every_steps"] = 10
        self.settings = s

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_real_model_count_matches_the_calculation(self):
        s = settings_module.load_settings()
        m = self.model.UKAMLModel.from_settings(s, s["word_pieces"])
        self.assertEqual(m.parameter_count(), settings_module.count_parameters(s))
        self.assertTrue(4_000_000 <= m.parameter_count() <= 6_000_000)

    def test_reading_stage_records_progress_and_keeps_best(self):
        run = self.tmp / "run"
        self.assertEqual(self.train.main(self.settings, run=run), 0)
        rows = list(csv.DictReader(open(run / "progress.csv")))
        self.assertEqual([r["step"] for r in rows], ["10", "20"])
        record = json.loads((run / "run-record.json").read_text())
        self.assertEqual(record["steps"], 20)
        self.assertEqual(record["settings"]["random_seed"], self.settings["random_seed"])
        self.assertTrue((run / "best.pt").exists() and (run / "sample.txt").exists())

    def test_carries_on_after_a_stop(self):
        run = self.tmp / "run"
        self.train.main(self.settings, run=run)
        more = copy.deepcopy(self.settings)
        more["stage_1_reading"]["max_steps"] = 30
        self.train.main(more, run=run)
        rows = list(csv.DictReader(open(run / "progress.csv")))
        self.assertEqual([r["step"] for r in rows], ["10", "20", "30"])

    def test_time_limit_stops_and_best_model_still_writes(self):
        run = self.tmp / "run"
        ticks = iter(range(0, 10**6, 400))        # each look at the clock moves on 400 seconds
        s = copy.deepcopy(self.settings)
        s["time_limit_minutes_per_stage"] = 30
        self.train.main(s, run=run, clock=lambda: next(ticks))
        record = json.loads((run / "run-record.json").read_text())
        self.assertEqual(record["stop_reason"], "time limit reached")
        self.assertLess(record["steps"], 20)
        self.assertTrue((run / "sample.txt").read_text().startswith("Customer due diligence"))

    def test_finish_after_a_stop_by_hand_writes_records_without_training(self):
        run = self.tmp / "run"
        self.train.main(self.settings, run=run)
        (run / "run-record.json").unlink()
        (run / "sample.txt").unlink()
        more = copy.deepcopy(self.settings)
        more["stage_1_reading"]["max_steps"] = 30
        self.train.main(more, run=run, finish_reason="stopped by hand: held-back loss no longer improving")
        rows = list(csv.DictReader(open(run / "progress.csv")))
        self.assertEqual([r["step"] for r in rows], ["10", "20"])      # no more steps were trained
        record = json.loads((run / "run-record.json").read_text())
        self.assertEqual(record["stop_reason"], "stopped by hand: held-back loss no longer improving")
        self.assertEqual(record["steps"], 20)
        self.assertTrue((run / "sample.txt").exists())


if __name__ == "__main__":
    unittest.main()
