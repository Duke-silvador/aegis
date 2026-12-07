import unittest
from aegis.fusion import fuse_events, _combine_trust
from aegis.threat_monitor import to_disruptions
from aegis.audit import AuditLog


class FusionTests(unittest.TestCase):
    def test_combine_trust_noisy_or(self):
        self.assertAlmostEqual(_combine_trust([0.9]), 0.9, places=4)
        # two sources increase confidence
        c = _combine_trust([0.9, 0.8])
        self.assertGreater(c, 0.9)
        self.assertLessEqual(c, 1.0)

    def test_dedupe_same_node_type(self):
        events = [
            {"id": "E1", "node": "PORT_X", "type": "cyberattack", "severity": 0.9, "trust": 0.9, "source": "a", "detail": "a"},
            {"id": "E2", "node": "PORT_X", "type": "cyberattack", "severity": 0.7, "trust": 0.8, "source": "b", "detail": "b"},
        ]
        fused = fuse_events(events)
        self.assertEqual(len(fused), 1)
        self.assertEqual(fused[0]["node"], "PORT_X")
        self.assertEqual(fused[0]["severity"], 0.9)
        self.assertEqual(fused[0]["event_count"], 2)
        self.assertIn("a", fused[0]["sources"])
        self.assertIn("b", fused[0]["sources"])
        self.assertGreater(fused[0]["confidence"], 0.9)

    def test_different_nodes_not_merged(self):
        events = [
            {"id": "E1", "node": "PORT_X", "type": "cyberattack", "severity": 0.9, "trust": 0.9, "source": "a", "detail": "a"},
            {"id": "E2", "node": "PORT_Y", "type": "weather", "severity": 0.4, "trust": 0.8, "source": "b", "detail": "b"},
        ]
        fused = fuse_events(events)
        self.assertEqual(len(fused), 2)

    def test_threat_monitor_uses_confidence(self):
        audit = AuditLog()
        fused = [{"id": "E1", "node": "PORT_X", "type": "cyberattack", "severity": 0.9, "trust": 0.9, "confidence": 0.98, "sources": ["a"]}]
        out = to_disruptions(fused, audit)
        self.assertEqual(out[0]["confidence"], 0.98)
        self.assertEqual(out[0]["sources"], ["a"])
