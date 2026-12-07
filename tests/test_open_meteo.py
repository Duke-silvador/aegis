import json
import os
import tempfile
import unittest
from aegis.feeds.open_meteo import weather_event_for_node
from aegis.guardian import check_event


class OpenMeteoTests(unittest.TestCase):
    def test_fetch_and_map_to_event(self):
        def fake_fetch(url):
            return {"current": {"wind_speed_10m": 30.0, "precipitation": 2.0, "weather_code": 61}}
        with tempfile.TemporaryDirectory() as td:
            cache = os.path.join(td, "cache.json")
            ev = weather_event_for_node("PORT_X", fetcher=fake_fetch, cache_path=cache)
            self.assertEqual(ev["node"], "PORT_X")
            self.assertEqual(ev["source"], "weather_api")
            self.assertTrue(0 <= ev["severity"] <= 1)
            self.assertTrue(check_event(ev)["ok"])  # goes through guardian cleanly

    def test_cache_used(self):
        calls = {"n": 0}
        def fake_fetch(url):
            calls["n"] += 1
            return {"current": {"wind_speed_10m": 10.0, "precipitation": 0.0, "weather_code": 1}}
        with tempfile.TemporaryDirectory() as td:
            cache = os.path.join(td, "cache.json")
            weather_event_for_node("PORT_Y", fetcher=fake_fetch, cache_path=cache)
            weather_event_for_node("PORT_Y", fetcher=fake_fetch, cache_path=cache)
            self.assertEqual(calls["n"], 1)

    def test_offline_fallback(self):
        def bad_fetch(url):
            raise RuntimeError("no network")
        with tempfile.TemporaryDirectory() as td:
            cache = os.path.join(td, "cache.json")
            ev = weather_event_for_node("AIR_1", fetcher=bad_fetch, cache_path=cache)
            self.assertIn("FALLBACK", ev["id"])
            self.assertTrue(check_event(ev)["ok"])

    def test_unknown_node_returns_none(self):
        ev = weather_event_for_node("NOWHERE", fetcher=lambda u: {})
        self.assertIsNone(ev)
