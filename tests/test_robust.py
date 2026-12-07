import unittest
from aegis.robust import evaluate_option, rank_options


class RobustTests(unittest.TestCase):
    def test_deterministic_with_seed(self):
        opt = {"hours": 10, "risk": 0.2, "cost_k": 50}
        a = evaluate_option(opt, n=200, seed=123)
        b = evaluate_option(opt, n=200, seed=123)
        self.assertEqual(a, b)

    def test_reports_expected_p90_success(self):
        opt = {"hours": 10, "risk": 0.2, "cost_k": 50}
        s = evaluate_option(opt, n=500, seed=1, delay_spread=0.5)
        self.assertIn("expected_hours", s)
        self.assertIn("p90_hours", s)
        self.assertIn("success_probability", s)
        self.assertGreaterEqual(s["p90_hours"], s["expected_hours"] - 0.01)
        self.assertGreater(s["expected_hours"], 10)  # delay adds hours
        self.assertLess(s["expected_hours"], 16)
        self.assertGreater(s["success_probability"], 0.7)
        self.assertLess(s["success_probability"], 0.9)

    def test_rank_options_annotates_and_sorts(self):
        options = [
            {"label": "RISKY", "hours": 5, "risk": 0.9, "cost_k": 10},
            {"label": "SAFE", "hours": 8, "risk": 0.05, "cost_k": 20},
        ]
        ranked = rank_options(options, n=300, seed=42)
        self.assertEqual(len(ranked), 2)
        self.assertIn("robust", ranked[0])
        # safer option should rank first
        self.assertEqual(ranked[0]["label"], "SAFE")
        self.assertGreater(ranked[0]["robust"]["success_probability"], ranked[1]["robust"]["success_probability"])
