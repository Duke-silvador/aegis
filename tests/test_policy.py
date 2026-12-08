import os
import unittest
from aegis.policy import can_read, dominates, filter_records, normalize_label, classify, DEFAULT_LABEL
from aegis.audit import AuditLog
from aegis.guardian import filter_events


class PolicyTests(unittest.TestCase):
    def test_dominance(self):
        self.assertTrue(dominates("SYNTHETIC-RESTRICTED", "UNCLASSIFIED-SYNTHETIC"))
        self.assertTrue(dominates("SYNTHETIC-RESTRICTED", "SYNTHETIC-RESTRICTED"))
        self.assertTrue(dominates("UNCLASSIFIED-SYNTHETIC", "UNCLASSIFIED-SYNTHETIC"))
        self.assertFalse(dominates("UNCLASSIFIED-SYNTHETIC", "SYNTHETIC-RESTRICTED"))

    def test_can_read_with_opa_fallback(self):
        old = os.environ.get("OPA_URL")
        os.environ["OPA_URL"] = "http://127.0.0.1:1"  # unreachable -> fallback
        try:
            self.assertFalse(can_read("UNCLASSIFIED-SYNTHETIC", "SYNTHETIC-RESTRICTED"))
            self.assertTrue(can_read("SYNTHETIC-RESTRICTED", "SYNTHETIC-RESTRICTED"))
        finally:
            if old is None:
                del os.environ["OPA_URL"]
            else:
                os.environ["OPA_URL"] = old

    def test_filter_records(self):
        recs = [
            {"id": 1, "classification": "UNCLASSIFIED-SYNTHETIC"},
            {"id": 2, "classification": "SYNTHETIC-RESTRICTED"},
            {"id": 3},  # default
        ]
        self.assertEqual([r["id"] for r in filter_records(recs, "UNCLASSIFIED-SYNTHETIC")], [1, 3])
        self.assertEqual([r["id"] for r in filter_records(recs, "SYNTHETIC-RESTRICTED")], [1, 2, 3])

    def test_normalize_and_classify(self):
        self.assertEqual(normalize_label("bogus"), DEFAULT_LABEL)
        self.assertEqual(classify("REJECTED"), "SYNTHETIC-RESTRICTED")
        self.assertEqual(classify("accepted"), "UNCLASSIFIED-SYNTHETIC")

    def test_audit_records_have_classification(self):
        audit = AuditLog()
        audit.record("x", "y", {"a": 1})
        self.assertEqual(audit.entries[0]["classification"], "UNCLASSIFIED-SYNTHETIC")
        self.assertTrue(audit.verify())

    def test_guardian_labels_rejected_as_restricted(self):
        audit = AuditLog()
        events = [{"id":"bad","source":"unknown","node":"PORT_X","type":"cyberattack","severity":0.9,"detail":"x"}]
        filter_events(events, audit)
        rejected = [e for e in audit.entries if e["action"] == "REJECTED"]
        self.assertTrue(rejected)
        self.assertEqual(rejected[0]["classification"], "SYNTHETIC-RESTRICTED")
