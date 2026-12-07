import os
import tempfile
import unittest
from aegis.persistence import init_db, load_stock, load_bom, load_manifest, record_approval, record_audit_entries, connect, migrate, seed_from_simdata
from aegis.audit import AuditLog
from aegis.simdata import STOCK, BOM, INBOUND_MANIFEST


class PersistenceTests(unittest.TestCase):
    def test_migrate_and_seed(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "test.db")
            conn = init_db(db)
            try:
                stock = load_stock(conn)
                self.assertEqual(stock["014567890"]["DEPOT_B"], 12)
                self.assertEqual(len(load_manifest(conn)), len(INBOUND_MANIFEST))
                bom = load_bom(conn)
                self.assertEqual(bom["PATROL-AC"]["014567890"], 2)
                # idempotent seed
                seeded = seed_from_simdata(conn)
                self.assertFalse(seeded)
            finally:
                conn.close()

    def test_record_approval_and_audit(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "test.db")
            conn = init_db(db)
            try:
                record_approval(conn, "SHP-100", "FASTEST", {"path": ["A", "B"]}, audit_hash="abc")
                row = conn.execute("SELECT * FROM approvals WHERE shipment='SHP-100'").fetchone()
                self.assertIsNotNone(row)
                self.assertEqual(row["option_label"], "FASTEST")

                audit = AuditLog()
                audit.record("guardian", "accepted", {"event": "E1"})
                audit.record("human_officer", "APPROVED", {"shipment": "SHP-100"})
                record_audit_entries(conn, audit.entries)
                n = conn.execute("SELECT COUNT(*) AS n FROM audit_entries").fetchone()["n"]
                self.assertEqual(n, 2)
                # idempotent
                record_audit_entries(conn, audit.entries)
                n2 = conn.execute("SELECT COUNT(*) AS n FROM audit_entries").fetchone()["n"]
                self.assertEqual(n2, 2)
            finally:
                conn.close()

    def test_migrations_versioned(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "test.db")
            conn = connect(db)
            try:
                versions = migrate(conn)
                self.assertIn(1, versions)
                versions2 = migrate(conn)
                self.assertEqual(versions, versions2)
            finally:
                conn.close()
