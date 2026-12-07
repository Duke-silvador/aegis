import os
import tempfile
import unittest

try:
    from fastapi.testclient import TestClient
    import api.main as api_main
    HAS_FASTAPI = True
except Exception:
    HAS_FASTAPI = False


@unittest.skipUnless(HAS_FASTAPI, "fastapi not installed")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        api_main.DB_PATH = os.path.join(self.td.name, "test.db")
        api_main.STATE.clear()
        self.client = TestClient(api_main.app)

    def tearDown(self):
        api_main.STATE.clear()
        self.td.cleanup()

    def test_state_endpoint(self):
        r = self.client.get("/api/state")
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertIn("disruptions", j)
        self.assertIn("plans", j)
        self.assertIn("guardian_rejected", j)
        self.assertTrue(j["audit_valid"])
        self.assertGreaterEqual(len(j["guardian_rejected"]), 2)  # E3 injection, E4 tampered

    def test_approve_verifies_and_records(self):
        state = self.client.get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        r = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0})
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertTrue(j["ok"])
        self.assertTrue(j["audit_valid"])
        # state shows approval
        state2 = self.client.get("/api/state").json()
        self.assertIn(ship, state2["approved"])

    def test_approve_invalid_index(self):
        state = self.client.get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        # out of schema range -> Pydantic validation error (422)
        r = self.client.post("/api/approve", json={"shipment": ship, "option_index": 999})
        self.assertEqual(r.status_code, 422)
        # in-range but invalid for this shipment -> business rule error (400)
        r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 20})
        self.assertEqual(r2.status_code, 400)

    def test_reject_endpoint(self):
        state = self.client.get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        r = self.client.post("/api/reject", json={"shipment": ship, "reason": "test"})
        self.assertEqual(r.status_code, 200)
        state2 = self.client.get("/api/state").json()
        self.assertIn(ship, state2["rejected_shipments"])

    def test_index_serves_html(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("AEGIS-LOG", r.text)
        self.assertIn("Synthetic", r.text)
