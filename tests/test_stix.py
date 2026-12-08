import json
import unittest
from aegis.feeds.stix_ingest import stix_bundle_to_events, SAMPLE_STIX_BUNDLE, load_bundle_json
from aegis.guardian import check_event, filter_events
from aegis.audit import AuditLog


class StixIngestTests(unittest.TestCase):
    def test_parses_indicator_and_attack_pattern(self):
        events = stix_bundle_to_events(SAMPLE_STIX_BUNDLE)
        self.assertEqual(len(events), 2)
        types = {e["type"] for e in events}
        self.assertEqual(types, {"cyberattack"})
        nodes = {e["node"] for e in events}
        self.assertEqual(nodes, {"PORT_X", "PORT_Y"})

    def test_events_pass_guardian(self):
        events = stix_bundle_to_events(SAMPLE_STIX_BUNDLE)
        for ev in events:
            r = check_event(ev)
            self.assertTrue(r["ok"], (ev["id"], r["reasons"]))

    def test_filter_events_accepts_bundle_events(self):
        audit = AuditLog()
        clean = filter_events(stix_bundle_to_events(SAMPLE_STIX_BUNDLE), audit)
        self.assertEqual(len(clean), 2)

    def test_ignores_unknown_types(self):
        bundle = {"type": "bundle", "objects": [{"type": "malware", "id": "malware--1", "name": "x"}]}
        self.assertEqual(stix_bundle_to_events(bundle), [])

    def test_invalid_bundle(self):
        self.assertEqual(stix_bundle_to_events({"type": "not-bundle"}), [])
        self.assertEqual(stix_bundle_to_events({}), [])

    def test_load_bundle_json(self):
        b = load_bundle_json(json.dumps(SAMPLE_STIX_BUNDLE))
        self.assertEqual(b["type"], "bundle")
