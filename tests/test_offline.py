import os
import unittest
from unittest import mock

from aegis.explain import brief_options
from aegis.feeds.open_meteo import weather_event_for_node


class OfflineModeTests(unittest.TestCase):
    def setUp(self):
        os.environ["AEGIS_OFFLINE"] = "1"

    def tearDown(self):
        os.environ.pop("AEGIS_OFFLINE", None)

    def test_weather_feed_no_outbound_call(self):
        called = {"n": 0}
        def fetcher(url):
            called["n"] += 1
            raise AssertionError("network call attempted in offline mode")
        ev = weather_event_for_node("FOB_NORTH", fetcher=fetcher)
        self.assertEqual(called["n"], 0)
        self.assertIsNotNone(ev)
        self.assertIn("OFFLINE", ev["id"])
        self.assertEqual(ev["source"], "weather_api")

    def test_explainer_no_outbound_call(self):
        called = {"n": 0}
        def boom(*a, **k):
            called["n"] += 1
            raise AssertionError("network call attempted in offline mode")
        with mock.patch("urllib.request.urlopen", side_effect=boom):
            text = brief_options("SHP-100", [{"label":"FASTEST","warehouse":"A","path":["A","B"],"hours":1,"cost_k":1,"risk":0.1,"robust":{}}], provider="anthropic")
        self.assertEqual(called["n"], 0)
        self.assertIn("SHP-100", text)

    def test_explainer_uses_template_in_offline(self):
        os.environ["LLM_PROVIDER"] = "anthropic"
        os.environ["ANTHROPIC_API_KEY"] = "fake"
        try:
            with mock.patch("urllib.request.urlopen", side_effect=AssertionError("no network")):
                text = brief_options("SHP-100", [{"label":"FASTEST","warehouse":"A","path":["A","B"],"hours":1,"cost_k":1,"risk":0.1,"robust":{}}])
            self.assertIn("display-only", text.lower())
        finally:
            os.environ.pop("LLM_PROVIDER", None)
            os.environ.pop("ANTHROPIC_API_KEY", None)
