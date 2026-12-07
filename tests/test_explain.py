import os
import unittest
from aegis.explain import brief_options, _sanitize
from aegis.orchestrator import run


class ExplainTests(unittest.TestCase):
    def test_template_briefing_is_deterministic(self):
        options = [{"label":"FASTEST","warehouse":"DEPOT_B","path":["DEPOT_B","AIR_2","FOB_NORTH"],"hours":10,"cost_k":264,"risk":0.335,"robust":{"p90_hours":14.0,"success_probability":0.67}}]
        a = brief_options("SHP-100", options, provider="mock")
        b = brief_options("SHP-100", options, provider="mock")
        self.assertEqual(a, b)
        self.assertIn("SHP-100", a)
        self.assertIn("FASTEST", a)
        self.assertIn("manual", a.lower())

    def test_sanitize_removes_control_chars_and_limits(self):
        dirty = "hello\x00\x01world" + ("x" * 5000)
        clean = _sanitize(dirty)
        self.assertNotIn("\x00", clean)
        self.assertLessEqual(len(clean), 2005)

    def test_explainer_failure_does_not_affect_plans(self):
        # force provider that will fail (bad host) but should fall back
        res = run(approver=None)
        plans_before = {k: [o["label"] for o in v] for k, v in res["plans"].items()}
        old = os.environ.get("OLLAMA_HOST")
        os.environ["OLLAMA_HOST"] = "http://127.0.0.1:1"  # connection refused fast
        try:
            for ship, opts in res["plans"].items():
                text = brief_options(ship, opts, impact_rows=res["impact"]["affected"], provider="ollama")
                self.assertIsInstance(text, str)
                self.assertTrue(len(text) > 0)
        finally:
            if old is None:
                del os.environ["OLLAMA_HOST"]
            else:
                os.environ["OLLAMA_HOST"] = old
        plans_after = {k: [o["label"] for o in v] for k, v in res["plans"].items()}
        self.assertEqual(plans_before, plans_after)

    def test_no_options(self):
        text = brief_options("SHP-X", [], provider="mock")
        self.assertIn("No feasible", text)
