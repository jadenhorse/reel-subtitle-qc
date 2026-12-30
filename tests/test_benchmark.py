import importlib.util
from pathlib import Path
import unittest

P = Path(__file__).resolve().parents[1] / "examples/benchmark/run.py"


class BenchmarkTests(unittest.TestCase):
    def load(self):
        spec = importlib.util.spec_from_file_location("reelqc_bench", P)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_metrics_keep_misses_and_unscored(self):
        m = self.load()
        rows = [
            {"needs_review": True, "state": "REVIEW", "similarity": None},
            {"needs_review": True, "state": "NO_SIGNAL", "similarity": .98},
            {"needs_review": False, "state": "REVIEW", "similarity": .2},
            {"needs_review": False, "state": "NO_SIGNAL", "similarity": .95},
        ]
        self.assertEqual(m.metrics(rows), {
            "tp": 1, "fp": 1, "tn": 1, "fn": 1, "unscored": 1,
            "precision": .5, "recall": .5, "specificity": .5,
        })

    def test_fixture_separates_hard_negatives_and_positives(self):
        m = self.load()
        cases = m.load_cases()
        self.assertEqual(len(cases), 30)
        self.assertEqual(len({r["id"] for r in cases}), 30)
        for lang in ("zh-CN", "pt-BR"):
            selected = [r for r in cases if r["language"] == lang]
            self.assertEqual(len(selected), 15)
            self.assertTrue(any(r["category"] == "negation" and r["needs_review"] for r in selected))
            self.assertTrue(any(r["category"] == "paraphrase" and not r["needs_review"] for r in selected))
            self.assertTrue(any(r["category"] == "missing" and r["needs_review"] for r in selected))

    def test_zero_denominator_is_unknown(self):
        m = self.load()
        self.assertIsNone(m.metrics([])["precision"])
        self.assertIsNone(m.metrics([])["recall"])


if __name__ == "__main__":
    unittest.main()
