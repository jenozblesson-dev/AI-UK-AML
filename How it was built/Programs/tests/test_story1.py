"""Tests for story 1 (laptop check and settings). Run: python -m unittest discover tests

The tests pretend to be laptops with and without a usable card, so they
run anywhere, even on a computer with no graphics card.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import check_laptop
import settings as settings_module


class FakeTensor:
    def __init__(self, n):
        self.n = n
    def __matmul__(self, other):
        return FakeTensor(self.n)
    def sum(self):
        return SimpleNamespace(item=lambda: float(self.n) ** 3)


def fake_torch(card_seen=True, sum_works=True):
    def ones(shape, device):
        if not sum_works:
            raise RuntimeError("CUDA error: no kernel image is available")
        return FakeTensor(shape[0])
    return SimpleNamespace(
        __version__="2.5.1+cu121",
        ones=ones,
        cuda=SimpleNamespace(
            is_available=lambda: card_seen,
            get_device_properties=lambda i: SimpleNamespace(
                name="NVIDIA GeForce RTX 3050 Laptop GPU", total_memory=4 * 1024**3),
        ),
    )


class Story1(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [
            mock.patch.object(check_laptop, "RECORD", self.tmp / "runs" / "laptop-check.md"),
            mock.patch.object(check_laptop, "QUESTIONS", self.tmp / "questions.md"),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_usable_card_is_named(self):
        self.assertEqual(check_laptop.main(fake_torch()), 0)
        record = (self.tmp / "runs" / "laptop-check.md").read_text()
        self.assertIn("Graphics card usable: yes", record)
        self.assertIn("NVIDIA GeForce RTX 3050 Laptop GPU, 4.0 GB", record)
        self.assertIn("Result: the graphics card can be used for training.", record)
        self.assertFalse((self.tmp / "questions.md").exists())

    def test_no_card_stops_and_asks(self):
        self.assertEqual(check_laptop.main(fake_torch(card_seen=False)), 1)
        self.assertIn("cannot see an NVIDIA graphics card", (self.tmp / "questions.md").read_text())

    def test_card_seen_but_broken_stops_and_asks(self):
        self.assertEqual(check_laptop.main(fake_torch(sum_works=False)), 1)
        self.assertIn("test sum on it failed", (self.tmp / "questions.md").read_text())

    def test_no_pytorch_stops_and_asks(self):
        with mock.patch.dict("sys.modules", {"torch": None}):
            self.assertEqual(check_laptop.main(), 1)
        self.assertIn("PyTorch is not installed", (self.tmp / "questions.md").read_text())

    def test_changed_setting_shows_in_record(self):
        changed = copy.deepcopy(settings_module.load_settings())
        changed["random_seed"] = 42
        path = self.tmp / "settings.json"
        path.write_text(json.dumps(changed))
        with mock.patch.object(check_laptop, "load_settings",
                               lambda: settings_module.load_settings(path)):
            check_laptop.main(fake_torch())
        self.assertIn("Random seed: 42", (self.tmp / "runs" / "laptop-check.md").read_text())

    def test_parameter_count_inside_limits(self):
        count = settings_module.count_parameters(settings_module.load_settings())
        self.assertTrue(4_000_000 <= count <= 6_000_000, count)

    def test_too_big_model_is_refused(self):
        big = copy.deepcopy(settings_module.load_settings())
        big["model"]["width"] = 512
        with self.assertRaises(ValueError) as ctx:
            settings_module.check_settings(big)
        self.assertIn("outside", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
