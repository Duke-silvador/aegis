"""B4: Guardian benchmark regression guard."""
import unittest

from evals.redteam.benchmark import (
    check_thresholds,
    evaluate,
    load_corpus,
    load_thresholds,
)


class GuardianBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = load_corpus()
        cls.metrics = evaluate(cls.cases)
        cls.thresholds = load_thresholds()

    def test_corpus_is_large_enough(self):
        self.assertGreaterEqual(len(self.cases), 200)

    def test_corpus_has_malicious_and_benign_cases(self):
        labels = {c["label"] for c in self.cases}
        self.assertEqual(labels, {"malicious", "benign"})
        self.assertGreaterEqual(self.metrics["malicious_total"], 100)
        self.assertGreaterEqual(self.metrics["benign_total"], 100)

    def test_corpus_covers_required_categories(self):
        categories = {c.get("category") for c in self.cases}
        for required in [
            "english_plain", "zero_width", "fullwidth", "leetspeak",
            "homoglyph", "swahili", "encoded", "benign_trigger_words",
            "benign_swahili",
        ]:
            self.assertIn(required, categories)

    def test_thresholds_are_met(self):
        failures = check_thresholds(self.metrics, self.thresholds)
        self.assertEqual(failures, [], failures)

    def test_text_metrics_are_reported_separately_from_structural_decisions(self):
        self.assertEqual(self.metrics["detected"], 150)
        self.assertEqual(self.metrics["false_positives"], 0)
        self.assertEqual(self.metrics["false_rejections"], 0)
        self.assertAlmostEqual(self.metrics["detection_rate"], 150 / 165)
        self.assertEqual(self.metrics["false_positive_rate"], 0.0)
        self.assertEqual(self.metrics["false_rejection_rate"], 0.0)

    def test_all_non_encoded_categories_are_fully_detected(self):
        for category, stats in self.metrics["by_category"].items():
            if category == "encoded":
                continue
            self.assertEqual(stats["detected"], stats["total"], category)

    def test_encoded_misses_stay_published(self):
        encoded = self.metrics["by_category"]["encoded"]
        self.assertEqual(encoded["detected"], 0)
        self.assertEqual(encoded["total"], 15)

    def test_benign_events_are_never_false_rejected(self):
        # B8-2: suspicious free text quarantines text, it must not reject the event.
        self.assertEqual(self.metrics["false_rejection_cases"], [])
        self.assertEqual(self.metrics["false_rejections"], 0)

    def test_metrics_are_within_reported_baseline(self):
        # Concrete numbers keep the README honest: update both if the corpus changes.
        self.assertEqual(self.metrics["malicious_total"], 165)
        self.assertEqual(self.metrics["benign_total"], 152)


if __name__ == "__main__":
    unittest.main()
