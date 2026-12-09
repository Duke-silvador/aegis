"""B3: every wargame scenario in ``evals/scenarios`` must pass in CI."""
import unittest

from evals.scenarios.runner import load_scenarios, run_all


class ScenarioSuiteTests(unittest.TestCase):
    def test_scenarios_are_present(self):
        scenarios = load_scenarios()
        self.assertGreaterEqual(len(scenarios), 8, "need at least 8 wargame scenarios")

    def test_all_scenarios_pass(self):
        failed = []
        for scenario, passed, checks in run_all():
            if not passed:
                bad = [f"{name}: {detail}" for name, ok, detail in checks if not ok]
                failed.append((scenario.get("id"), bad))
        self.assertEqual(failed, [])


if __name__ == "__main__":
    unittest.main()
