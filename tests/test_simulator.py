import unittest

from aegis.simulator import verify
from aegis.solver import plan_dijkstra


class SimulatorIndependentVerificationTests(unittest.TestCase):
    def test_fabricated_edge_rejected(self):
        # DEPOT_A -> FOB_NORTH is not an edge in EDGES.
        opt = {"warehouse": "DEPOT_A", "niin": "016000222", "qty": 5,
               "path": ["DEPOT_A", "FOB_NORTH"], "hours": 0, "cost_k": 0}
        self.assertFalse(verify(opt, set())["passed"])

    def test_wrong_start_warehouse_rejected(self):
        opt = {"warehouse": "DEPOT_B", "niin": "015550001", "qty": 3,
               "path": ["DEPOT_C", "AIR_2", "FOB_NORTH"], "hours": 12, "cost_k": 266}
        self.assertFalse(verify(opt, set())["passed"])

    def test_wrong_destination_rejected(self):
        opt = {"warehouse": "DEPOT_C", "niin": "015550001", "qty": 3,
               "path": ["DEPOT_C", "AIR_2"], "hours": 5, "cost_k": 6}
        self.assertFalse(verify(opt, set())["passed"])

    def test_understated_hours_rejected(self):
        opt = {"warehouse": "DEPOT_A", "niin": "016000222", "qty": 5,
               "path": ["DEPOT_A", "PORT_X", "FOB_NORTH"], "hours": 1, "cost_k": 100}
        self.assertFalse(verify(opt, set())["passed"])

    def test_over_capacity_edge_rejected(self):
        # Air leg capacity is 8; qty 9 fits stock (DEPOT_B has 12) but not the air leg.
        opt = {"warehouse": "DEPOT_B", "niin": "014567890", "qty": 9,
               "path": ["DEPOT_B", "AIR_1", "FOB_NORTH"], "hours": 15, "cost_k": 228}
        self.assertFalse(verify(opt, set())["passed"])

    def test_insufficient_stock_rejected(self):
        opt = {"warehouse": "DEPOT_A", "niin": "014567890", "qty": 5,
               "path": ["DEPOT_A", "PORT_X", "FOB_NORTH"], "hours": 78, "cost_k": 100}
        self.assertFalse(verify(opt, set())["passed"])

    def test_solver_options_pass_independent_verification(self):
        opts = plan_dijkstra("014567890", 5, set())
        self.assertTrue(opts)
        for o in opts:
            self.assertTrue(verify(o, set())["passed"], o)


if __name__ == "__main__":
    unittest.main()
