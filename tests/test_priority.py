import unittest
from aegis.priority import weighted_objectives, priority_for_shipment, priority_for_platform
from aegis.solver import OBJECTIVES, plan_dijkstra
from aegis.simdata import EDGES


class PriorityTests(unittest.TestCase):
    def test_high_priority_scales_time_and_risk(self):
        base = OBJECTIVES
        hi = weighted_objectives(base, 1)
        lo = weighted_objectives(base, 3)
        self.assertGreater(hi["FASTEST"][0], lo["FASTEST"][0])
        self.assertGreater(hi["SAFEST"][2], lo["SAFEST"][2])
        # cost weight unchanged
        self.assertEqual(hi["BALANCED"][1], base["BALANCED"][1])

    def test_priority_for_shipment_picks_most_urgent(self):
        rows = [
            {"shipment": "S1", "priority": 3},
            {"shipment": "S1", "priority": 1},
            {"shipment": "S2", "priority": 2},
        ]
        self.assertEqual(priority_for_shipment("S1", rows), 1)
        self.assertEqual(priority_for_shipment("S2", rows), 2)
        self.assertEqual(priority_for_shipment("S3", rows), 3)

    def test_priority_for_platform(self):
        self.assertEqual(priority_for_platform("PATROL-AC"), 1)
        self.assertEqual(priority_for_platform("UNKNOWN"), 3)

    def test_weighted_objectives_still_produce_valid_plans(self):
        blocked = {"PORT_X"}
        restricted = {(a, b) for a, b, _, _, _, _, rs in EDGES if rs}
        for pri in (1, 2, 3):
            opts = plan_dijkstra("014567890", 5, blocked, objectives=weighted_objectives(OBJECTIVES, pri))
            self.assertTrue(opts)
            for o in opts:
                for a, b in zip(o["path"], o["path"][1:]):
                    self.assertNotIn((a, b), restricted)
                self.assertNotIn("PORT_X", o["path"])
