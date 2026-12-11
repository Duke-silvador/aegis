import os
import tempfile
import unittest
from unittest import mock

from tests.support import TEST_JWT_SECRET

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
        os.environ["AEGIS_DEV_AUTH"] = "1"
        os.environ["AEGIS_JWT_SECRET"] = TEST_JWT_SECRET
        self.client = TestClient(api_main.app)
        self.tok_a = self._token("officer-a")
        self.tok_b = self._token("officer-b")

    def tearDown(self):
        api_main.STATE.clear()
        self.td.cleanup()
        os.environ.pop("AEGIS_DEV_AUTH", None)
        os.environ.pop("AEGIS_JWT_SECRET", None)

    def _token(self, sub, role="approver", clearance="SYNTHETIC-RESTRICTED"):
        from aegis.auth import issue_dev_token
        return issue_dev_token(sub, role, clearance)

    def _auth(self, tok):
        return {"Authorization": f"Bearer {tok}"}

    def _get(self, path):
        return self.client.get(path, headers=self._auth(self.tok_a))

    def test_state_endpoint(self):
        r = self._get("/api/state")
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertIn("disruptions", j)
        self.assertIn("plans", j)
        self.assertIn("guardian_rejected", j)
        self.assertTrue(j["audit_valid"])
        self.assertGreaterEqual(len(j["guardian_rejected"]), 2)  # E3 injection, E4 tampered

    def test_state_map_payload_is_offline_and_complete(self):
        r = self._get("/api/state")
        self.assertEqual(r.status_code, 200)
        mp = r.json()["map"]
        self.assertEqual(set(mp.keys()), {"nodes", "edges", "destination"})
        self.assertEqual(mp["destination"], "FOB_NORTH")
        nodes = {n["id"]: n for n in mp["nodes"]}
        self.assertGreaterEqual(len(nodes), 9)
        self.assertIn("FOB_NORTH", nodes)
        self.assertIn("PORT_X", nodes)
        self.assertTrue(nodes["PORT_X"]["blocked"])  # disruption in the scripted scenario
        for node in nodes.values():
            self.assertIsInstance(node["lat"], float)
            self.assertIsInstance(node["lon"], float)
            self.assertIsInstance(node["blocked"], bool)
        restricted = [(e["from"], e["to"]) for e in mp["edges"] if e["restricted"]]
        self.assertIn(("PORT_Y", "PORT_Z"), restricted)
        self.assertIn(("PORT_Z", "FOB_NORTH"), restricted)
        # Map data must not contain any external tile/geocoding URLs.
        blob = str(mp).lower()
        for host in ("tile.", "openstreetmap", "mapbox", "googleapis", "arcgis"):
            self.assertNotIn(host, blob)

    def test_index_has_offline_map_and_no_external_tiles(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        html = r.text
        for marker in ('id="map"', 'id="routePicker"', 'id="optCompare"', "function renderMap(", "function selectRoute("):
            self.assertIn(marker, html)
        self.assertNotIn("<script src=", html)
        low = html.lower()
        for host in ("tile.openstreetmap", "mapbox", "googleapis", "arcgis", "leaflet"):
            self.assertNotIn(host, low)

    def test_approve_verifies_and_records(self):
        state = self._get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        # first approval -> pending (two-person rule)
        r = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0}, headers=self._auth(self.tok_a))
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertTrue(j["ok"])
        self.assertEqual(j["status"], "pending_second_approval")
        # second distinct approver -> approved
        r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0}, headers=self._auth(self.tok_b))
        self.assertEqual(r2.status_code, 200)
        j2 = r2.json()
        self.assertTrue(j2["ok"])
        self.assertEqual(j2["status"], "approved")
        self.assertTrue(j2["audit_valid"])
        # state shows approval
        state2 = self._get("/api/state").json()
        self.assertIn(ship, state2["approved"])

    def test_two_person_rule_blocks_same_approver(self):
        state = self._get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        r1 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0}, headers=self._auth(self.tok_a))
        self.assertEqual(r1.status_code, 200)
        r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0}, headers=self._auth(self.tok_a))
        self.assertEqual(r2.status_code, 409)

    def test_approve_requires_auth(self):
        state = self._get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        r = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0})
        self.assertEqual(r.status_code, 401)

    def test_approve_invalid_index(self):
        state = self._get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        # out of schema range -> Pydantic validation error (422)
        r = self.client.post("/api/approve", json={"shipment": ship, "option_index": 999}, headers=self._auth(self.tok_a))
        self.assertEqual(r.status_code, 422)
        # in-range but invalid for this shipment -> business rule error (400)
        r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 20}, headers=self._auth(self.tok_a))
        self.assertEqual(r2.status_code, 400)

    def test_reject_endpoint(self):
        state = self._get("/api/state").json()
        ship = next(iter(state["plans"].keys()))
        r = self.client.post("/api/reject", json={"shipment": ship, "reason": "test"}, headers=self._auth(self.tok_a))
        self.assertEqual(r.status_code, 200)
        state2 = self._get("/api/state").json()
        self.assertIn(ship, state2["rejected_shipments"])

    def _first_shipment(self):
        state = self._get("/api/state").json()
        return next(iter(state["plans"].keys()))

    def _approve_pair(self, ship, idx=0):
        r1 = self.client.post("/api/approve", json={"shipment": ship, "option_index": idx},
                              headers=self._auth(self.tok_a))
        self.assertEqual(r1.status_code, 200)
        r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": idx},
                              headers=self._auth(self.tok_b))
        self.assertEqual(r2.status_code, 200)
        return r2

    def test_approve_on_already_approved_is_409(self):
        ship = self._first_shipment()
        self._approve_pair(ship)
        r = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0},
                             headers=self._auth(self.tok_a))
        self.assertEqual(r.status_code, 409)

    def test_reject_after_approve_is_409(self):
        ship = self._first_shipment()
        self._approve_pair(ship)
        r = self.client.post("/api/reject", json={"shipment": ship, "reason": "late"},
                             headers=self._auth(self.tok_a))
        self.assertEqual(r.status_code, 409)

    def test_approve_after_reject_is_409(self):
        ship = self._first_shipment()
        r = self.client.post("/api/reject", json={"shipment": ship, "reason": "no"},
                             headers=self._auth(self.tok_a))
        self.assertEqual(r.status_code, 200)
        r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0},
                              headers=self._auth(self.tok_a))
        self.assertEqual(r2.status_code, 409)

    def test_persistence_failure_records_audit_and_reports_false(self):
        ship = self._first_shipment()
        r1 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0},
                              headers=self._auth(self.tok_a))
        self.assertEqual(r1.status_code, 200)
        with mock.patch.object(api_main, "_db", side_effect=RuntimeError("disk full")):
            r2 = self.client.post("/api/approve", json={"shipment": ship, "option_index": 0},
                                  headers=self._auth(self.tok_b))
        self.assertEqual(r2.status_code, 200)
        j = r2.json()
        self.assertTrue(j["ok"])
        self.assertFalse(j["persisted"])
        audit = self.client.get("/api/audit", headers=self._auth(self.tok_a)).json()
        actions = [e["action"] for e in audit["entries"]]
        self.assertIn("PERSISTENCE_FAILED", actions)
        self.assertTrue(audit["valid"])

    def test_read_endpoints_role_matrix(self):
        for role in ("viewer", "planner", "approver", "auditor", "admin"):
            tok = self._token("user-" + role, role=role)
            for path in ("/api/state", "/api/audit"):
                r = self.client.get(path, headers=self._auth(tok))
                self.assertEqual(r.status_code, 200, (role, path, r.text))

    def test_read_endpoints_fail_closed(self):
        for path in ("/api/state", "/api/audit"):
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.client.get(path, headers=self._auth("not-a-jwt")).status_code, 401)
        unknown = self._token("intruder", role="intruder")
        self.assertEqual(self.client.get("/api/state", headers=self._auth(unknown)).status_code, 403)
        self.assertEqual(self.client.get("/api/audit", headers=self._auth(unknown)).status_code, 403)

    def test_reset_requires_admin_and_dev_mode(self):
        state = self._get("/api/state").json()
        before = state["audit_count"]
        # no token -> 401
        self.assertEqual(self.client.post("/api/reset").status_code, 401)
        # approver is not admin -> 403
        self.assertEqual(self.client.post("/api/reset", headers=self._auth(self.tok_a)).status_code, 403)
        # admin in dev mode -> 200 and audit count must not decrease
        admin = self._token("admin-a", role="admin")
        r = self.client.post("/api/reset", headers=self._auth(admin))
        self.assertEqual(r.status_code, 200)
        after = self._get("/api/state").json()["audit_count"]
        self.assertGreaterEqual(after, before)

    def test_reset_disabled_when_dev_auth_off(self):
        admin = self._token("admin-a", role="admin")
        os.environ["AEGIS_DEV_AUTH"] = "0"
        r = self.client.post("/api/reset", headers=self._auth(admin))
        self.assertEqual(r.status_code, 404)

    def test_index_serves_html(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("AEGIS-LOG", r.text)
        self.assertIn("Synthetic", r.text)
