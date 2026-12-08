import unittest
from aegis.ddil import connect, enqueue_event, enqueue_approval, list_pending_events, list_unsynced_approvals, sync, apply_lww


class DDILTests(unittest.TestCase):
    def test_gset_event_dedupe(self):
        c = connect(":memory:")
        e = {"id":"E1","node":"PORT_X","type":"cyberattack","severity":0.5,"detail":"x","source":"s"}
        self.assertTrue(enqueue_event(c, e))
        self.assertFalse(enqueue_event(c, e))  # duplicate ignored (G-Set idempotent)
        self.assertEqual(len(list_pending_events(c)), 1)

    def test_store_and_forward_queue(self):
        local = connect(":memory:")
        remote = connect(":memory:")
        enqueue_event(local, {"id":"E1","node":"PORT_X"})
        enqueue_approval(local, "SHP-100", "APPROVED", "alice", {"label":"FASTEST"}, ts=100.0)
        # link down: remote has nothing
        self.assertEqual(list_pending_events(remote), [])
        # sync when link restored
        res = sync(local, remote)
        self.assertEqual(res["merged_events"], 1)
        self.assertEqual(res["synced_approvals"], 1)
        self.assertEqual(list_pending_events(remote)[0]["id"], "E1")
        state = res["final_state"]
        self.assertEqual(state[0]["shipment"], "SHP-100")
        self.assertEqual(state[0]["decision"], "APPROVED")

    def test_lww_conflict_resolution_deterministic(self):
        local = connect(":memory:")
        remote = connect(":memory:")
        # conflicting approvals for same shipment while partitioned
        enqueue_approval(local, "SHP-100", "APPROVED", "alice", {"label":"FASTEST"}, ts=100.0)
        # remote got a later rejection
        enqueue_approval(remote, "SHP-100", "REJECTED", "bob", {"label":"FASTEST"}, ts=200.0)
        # mark remote as applied
        apply_lww(remote, {"shipment":"SHP-100","decision":"REJECTED","actor":"bob","option_json":"{\"label\":\"FASTEST\"}","ts":200.0})
        res = sync(local, remote)
        # LWW: later ts (200) wins -> REJECTED
        final = {r["shipment"]: r for r in res["final_state"]}
        self.assertEqual(final["SHP-100"]["decision"], "REJECTED")
        self.assertEqual(final["SHP-100"]["actor"], "bob")

    def test_partition_reconcile_converges(self):
        a = connect(":memory:")
        b = connect(":memory:")
        # partition: different events on each side
        enqueue_event(a, {"id":"E1","node":"PORT_X"})
        enqueue_event(b, {"id":"E2","node":"PORT_Y"})
        enqueue_approval(a, "SHP-1", "APPROVED", "alice", {"label":"A"}, ts=10.0)
        enqueue_approval(b, "SHP-1", "APPROVED", "bob", {"label":"B"}, ts=10.0)  # same ts tie
        sync(a, b)
        # both sides should converge
        ea = {e["id"] for e in list_pending_events(a)}
        eb = {e["id"] for e in list_pending_events(b)}
        self.assertEqual(ea, {"E1","E2"})
        self.assertEqual(eb, {"E1","E2"})
        # deterministic tie-break (lexical tuple)
        sa = a.execute("SELECT * FROM lww_state WHERE shipment='SHP-1'").fetchone()
        sb = b.execute("SELECT * FROM lww_state WHERE shipment='SHP-1'").fetchone()
        self.assertEqual(tuple(sa), tuple(sb))
