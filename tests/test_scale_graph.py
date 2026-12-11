"""B5: scale-network invariants and a Dijkstra smoke test."""
import unittest
from unittest import mock

import aegis.solver as solver
from evals.scale.graph import build_network


class ScaleNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.net = build_network()

    def test_network_is_large_enough(self):
        self.assertGreaterEqual(len(self.net["nodes"]), 500)
        self.assertGreaterEqual(len(self.net["edges"]), 2000)

    def test_edges_reference_known_nodes(self):
        nodes = set(self.net["nodes"])
        for a, b, *_rest in self.net["edges"]:
            self.assertIn(a, nodes)
            self.assertIn(b, nodes)

    def test_backbone_route_is_feasible(self):
        adj = {}
        for a, b, _mode, _h, _c, _r, restricted in self.net["edges"]:
            if restricted:
                continue
            adj.setdefault(a, []).append(b)
        starts = list(self.net["stock"]["BENCH"])
        seen = set(starts)
        frontier = list(starts)
        while frontier:
            node = frontier.pop()
            if node == self.net["dest"]:
                return
            for nxt in adj.get(node, []):
                if nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
        self.fail("no non-restricted path from stock to destination")

    def test_dijkstra_solves_large_network(self):
        net = self.net
        with mock.patch.multiple(
            solver,
            EDGES=net["edges"],
            STOCK=net["stock"],
            DESTINATION=net["dest"],
            MODE_CAPACITY=net["capacity"],
        ):
            options = solver.plan_dijkstra(
                "BENCH", 1, set(), dest=net["dest"],
                stock=net["stock"], mode_capacity=net["capacity"],
            )
        self.assertEqual(len(options), 3)
        self.assertEqual({o["label"] for o in options},
                         {"FASTEST", "SAFEST", "BALANCED"})


if __name__ == "__main__":
    unittest.main()
