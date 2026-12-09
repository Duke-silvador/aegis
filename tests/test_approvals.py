import unittest
from unittest import mock

from aegis.approvals import ApprovalError, TwoPersonApproval
from aegis.audit import AuditLog
from aegis.solver import plan_dijkstra
from aegis.orchestrator import run
import main as cli


class TwoPersonCoreTests(unittest.TestCase):
    def setUp(self):
        self.audit = AuditLog()
        self.gate = TwoPersonApproval(self.audit, set())
        self.opts = plan_dijkstra("014567890", 5, set())
        self.assertTrue(self.opts)

    def test_first_pending_same_actor_blocked_second_actor_approves(self):
        r1 = self.gate.approve("SHP-X", 0, self.opts, "alice", "approver")
        self.assertEqual(r1["status"], "pending_second_approval")
        with self.assertRaises(ApprovalError) as ctx:
            self.gate.approve("SHP-X", 0, self.opts, "alice", "approver")
        self.assertEqual(ctx.exception.status_code, 409)
        r2 = self.gate.approve("SHP-X", 0, self.opts, "bob", "approver")
        self.assertEqual(r2["status"], "approved")
        self.assertIn("SHP-X", self.gate.approved)
        actions = [e["action"] for e in self.audit.entries]
        self.assertIn("APPROVAL_PENDING", actions)
        self.assertIn("APPROVED", actions)

    def test_double_decision_blocked_both_orders(self):
        self.gate.approve("SHP-X", 0, self.opts, "alice", "approver")
        self.gate.approve("SHP-X", 0, self.opts, "bob", "approver")
        with self.assertRaises(ApprovalError) as ctx:
            self.gate.approve("SHP-X", 0, self.opts, "carol", "approver")
        self.assertEqual(ctx.exception.status_code, 409)
        with self.assertRaises(ApprovalError) as ctx2:
            self.gate.reject("SHP-X", "late", "carol")
        self.assertEqual(ctx2.exception.status_code, 409)

    def test_reject_then_approve_blocked(self):
        self.gate.reject("SHP-X", "no", "alice")
        with self.assertRaises(ApprovalError) as ctx:
            self.gate.approve("SHP-X", 0, self.opts, "alice", "approver")
        self.assertEqual(ctx.exception.status_code, 409)


class OrchestratorEntryPointTests(unittest.TestCase):
    def test_orchestrator_uses_two_person_core(self):
        def approver(ship, opts, gate):
            gate.approve(ship, 0, opts, "alice", "approver")
            gate.approve(ship, 0, opts, "bob", "approver")

        res = run(approver=approver)
        self.assertTrue(res["approved"])
        actions = [e["action"] for e in res["audit"].entries]
        self.assertIn("APPROVAL_PENDING", actions)
        self.assertIn("APPROVED", actions)

    def test_orchestrator_blocks_same_actor(self):
        def approver(ship, opts, gate):
            gate.approve(ship, 0, opts, "alice", "approver")
            gate.approve(ship, 0, opts, "alice", "approver")

        with self.assertRaises(ApprovalError) as ctx:
            run(approver=approver)
        self.assertEqual(ctx.exception.status_code, 409)


class CliEntryPointTests(unittest.TestCase):
    def _gate(self):
        return TwoPersonApproval(AuditLog(), set())

    def test_cli_requires_second_distinct_actor(self):
        gate = self._gate()
        opts = plan_dijkstra("014567890", 5, set())
        with mock.patch("builtins.input", side_effect=["0", "alice", "0", "bob"]):
            cli.cli_approver("SHP-CLI", opts, gate)
        self.assertIn("SHP-CLI", gate.approved)
        self.assertIn("APPROVED", [e["action"] for e in gate.audit.entries])

    def test_cli_same_actor_cannot_approve(self):
        gate = self._gate()
        opts = plan_dijkstra("014567890", 5, set())
        with mock.patch("builtins.input", side_effect=["0", "alice", "0", "alice"]):
            cli.cli_approver("SHP-CLI", opts, gate)
        self.assertNotIn("SHP-CLI", gate.approved)
        self.assertNotIn("APPROVED", [e["action"] for e in gate.audit.entries])


if __name__ == "__main__":
    unittest.main()
