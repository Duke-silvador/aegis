import unittest
from aegis.capacity import mode_can_carry, allowed_edge_for_qty
from aegis.solver import plan_dijkstra
from aegis.simdata import EDGES, MODE_CAPACITY


class CapacityTests(unittest.TestCase):
    def test_mode_can_carry(self):
        self.assertTrue(mode_can_carry("air", 8))
        self.assertFalse(mode_can_carry("air", 9))
        self.assertTrue(mode_can_carry("sea", 50))

    def test_allowed_edge_respects_capacity_and_restriction(self):
        # restricted edge
        restricted = [e for e in EDGES if e[6]][0]
        self.assertFalse(allowed_edge_for_qty(restricted, 1, set()))
        # air edge with too much qty
        air_edge = [e for e in EDGES if e[2] == "air"][0]
        self.assertFalse(allowed_edge_for_qty(air_edge, 99, set()))
        self.assertTrue(allowed_edge_for_qty(air_edge, 1, set()))

    def test_solver_respects_capacity(self):
        # qty 10 cannot go by air (cap 8), so paths must not include air edges
        opts = plan_dijkstra("015550001", 10, {"PORT_X"})
        self.assertTrue(opts)
        for o in opts:
            for a, b in zip(o["path"], o["path"][1:]):
                modes = [e[2] for e in EDGES if e[0] == a and e[1] == b]
                for m in modes:
                    self.assertLessEqual(10, MODE_CAPACITY[m])
        # ensure at least one feasible sea path exists but no air used
        for o in opts:
            modes_used = []
            for a, b in zip(o["path"], o["path"][1:]):
                modes_used += [e[2] for e in EDGES if e[0] == a and e[1] == b]
            self.assertNotIn("air", modes_used)

    def test_solver_no_route_when_all_modes_too_small(self):
        # absurd qty exceeds all modes
        opts = plan_dijkstra("014567890", 999, set())
        self.assertEqual(opts, [])
