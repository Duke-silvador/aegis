"""B1: multi-commodity, time-expanded CP-SAT optimizer vs brute force."""
import itertools
import random
import unittest

from aegis.optimizer_v2 import (
    Commodity,
    brute_force_optimum,
    solve_multi_commodity,
)
from aegis.simdata import DESTINATION
from aegis.simulator import verify


def random_instance(seed):
    """Small layered DAG: sources -> mids -> dest. Backbone is always feasible."""
    rng = random.Random(seed)
    n_src = rng.randint(1, 2)
    n_mid = rng.randint(1, 3)
    sources = [f"S{i}" for i in range(n_src)]
    mids = [f"M{i}" for i in range(n_mid)]
    dest = "D"
    edges = []
    backbone = set()

    def add(a, b):
        mode = rng.choice(["road", "sea", "air"])
        h = rng.randint(1, 8)
        c = rng.randint(1, 40)
        r = round(rng.uniform(0.0, 0.8), 3)
        idx = len(edges)
        edges.append((a, b, mode, h, c, r, False))
        return idx

    backbone.add(add(sources[0], mids[0]))
    backbone.add(add(mids[0], dest))
    for s in sources:
        for m in mids:
            if rng.random() < 0.7:
                add(s, m)
        if rng.random() < 0.5:
            add(s, dest)
    for m in mids[1:]:
        if rng.random() < 0.7:
            add(m, dest)

    # Mark at most two non-backbone edges restricted.
    extra = [i for i in range(len(edges)) if i not in backbone]
    rng.shuffle(extra)
    for i in extra[: rng.randint(0, min(2, len(extra)))]:
        a, b, mode, h, c, r, _ = edges[i]
        edges[i] = (a, b, mode, h, c, r, True)

    capacity = {
        "road": rng.choice([2, 3, 5, 10]),
        "sea": rng.choice([10, 20, 100]),
        "air": rng.choice([2, 4, 8]),
    }
    blocked = set()
    if rng.random() < 0.3 and len(mids) > 1:
        blocked.add(rng.choice(mids[1:]))

    commodities, stock = [], {}
    for i in range(rng.randint(1, 2)):
        niin = f"N{i}"
        qty = rng.randint(1, 3)
        stock[niin] = {s: rng.randint(0, 6) for s in sources}
        if rng.random() < 0.5:
            stock[niin][rng.choice(sources)] = qty + rng.randint(0, 3)
        window = None
        if rng.random() < 0.5:
            window = (0, rng.randint(5, 30))
        commodities.append(Commodity(
            id=f"c{i}", niin=niin, qty=qty, sources=tuple(sources),
            priority=rng.randint(1, 3), window=window, dest=dest,
        ))
    return {
        "commodities": commodities, "blocked": blocked, "edges": edges,
        "capacity": capacity, "stock": stock, "dest": dest,
    }


def _check_assignments(test, inst, result):
    edges = inst["edges"]
    load = {}
    for a in result["assignments"]:
        test.assertNotIn(a["warehouse"], inst["blocked"])
        test.assertTrue(set(a["path"]).isdisjoint(inst["blocked"]))
        test.assertEqual(a["path"][0], a["warehouse"])
        test.assertEqual(a["path"][-1], inst["dest"])
        edge_ids = a.get("edge_ids") or []
        test.assertEqual(len(edge_ids), len(a["path"]) - 1, a)
        travel = 0
        cost = 0.0
        surv = 1.0
        for (x, y), idx in zip(zip(a["path"], a["path"][1:]), edge_ids):
            a0, b0, mode, h, c, r, restricted = edges[idx]
            test.assertEqual((a0, b0), (x, y))
            test.assertFalse(restricted, idx)
            travel += h
            cost += c
            surv *= 1 - r
            load[idx] = load.get(idx, 0) + a["qty"]
        test.assertEqual(a["hours"], travel)
        test.assertAlmostEqual(a["cost_k"], cost, places=6)
        test.assertAlmostEqual(a["risk"], round(1 - surv, 3), places=6)
        if a.get("window"):
            lo, hi = a["window"]
            test.assertGreaterEqual(a["arrival"], lo)
            test.assertLessEqual(a["arrival"], hi)
    for idx, total in load.items():
        mode = edges[idx][2]
        test.assertLessEqual(total, inst["capacity"][mode], (idx, total))


class OptimizerV2OptimalityTests(unittest.TestCase):
    def test_matches_bruteforce_objective_on_50_seeded_small_graphs(self):
        checked = 0
        for seed in range(50):
            inst = random_instance(seed)
            bf = brute_force_optimum(**inst)
            got = solve_multi_commodity(**inst, time_limit=5.0)
            if bf["status"] == "optimal":
                self.assertEqual(got["status"], "optimal", seed)
                self.assertEqual(got["objective"], bf["objective"], seed)
                _check_assignments(self, inst, got)
                checked += 1
            else:
                self.assertEqual(got["status"], "infeasible", seed)
        self.assertGreater(checked, 0, "no feasible random instances were tested")


class OptimizerV2ConstraintTests(unittest.TestCase):
    def test_restricted_and_blocked_removed_on_simdata(self):
        commodities = [
            Commodity("c1", "014567890", 3, ("DEPOT_B", "DEPOT_C"), priority=1),
            Commodity("c2", "015550001", 3, ("DEPOT_C",), priority=2),
        ]
        blocked = {"PORT_X"}
        res = solve_multi_commodity(commodities, blocked=blocked)
        self.assertIn(res["status"], ("optimal", "feasible"))
        restricted = {(a, b) for a, b, *_m, rs in __import__(
            "aegis.simdata", fromlist=["EDGES"]).EDGES if rs}
        for a in res["assignments"]:
            self.assertTrue(set(a["path"]).isdisjoint(blocked))
            for x, y in zip(a["path"], a["path"][1:]):
                self.assertNotIn((x, y), restricted)
            self.assertTrue(verify({**a, "warehouse": a["warehouse"]}, blocked)["passed"])

    def test_window_is_respected(self):
        # Backbone S0->M0->D takes 2+2=4 hours; a 0..3 window is infeasible.
        edges = [
            ("S0", "M0", "road", 2, 5, 0.1, False),
            ("M0", "D", "road", 2, 5, 0.1, False),
        ]
        stock = {"N": {"S0": 10}}
        tight = [Commodity("c", "N", 1, ("S0",), window=(0, 3), dest="D")]
        loose = [Commodity("c", "N", 1, ("S0",), window=(0, 4), dest="D")]
        self.assertEqual(
            solve_multi_commodity(tight, edges=edges, stock=stock, dest="D",
                                  capacity={"road": 10})["status"],
            "infeasible")
        ok = solve_multi_commodity(loose, edges=edges, stock=stock, dest="D",
                                   capacity={"road": 10})
        self.assertEqual(ok["status"], "optimal")
        self.assertEqual(ok["assignments"][0]["arrival"], 4)

    def test_shared_capacity_forces_different_times_or_modes(self):
        # Two commodities, one road arc cap 1, and one sea arc cap 5.
        edges = [
            ("S", "D", "road", 1, 1, 0.0, False),
            ("S", "D", "sea", 2, 2, 0.0, False),
        ]
        commodities = [
            Commodity("c1", "N1", 1, ("S",), priority=1, dest="D"),
            Commodity("c2", "N2", 1, ("S",), priority=2, dest="D"),
        ]
        res = solve_multi_commodity(
            commodities, edges=edges, stock={"N1": {"S": 5}, "N2": {"S": 5}},
            dest="D", capacity={"road": 1, "sea": 5})
        self.assertEqual(res["status"], "optimal")
        uses_road = sum(1 for a in res["assignments"] if a["hours"] == 1)
        self.assertLessEqual(uses_road, 1)

    def test_no_option_when_all_sources_blocked(self):
        commodities = [Commodity("c", "N", 1, ("S0",), dest="D")]
        edges = [("S0", "D", "road", 1, 1, 0.0, False)]
        res = solve_multi_commodity(
            commodities, blocked={"S0"}, edges=edges, stock={"N": {"S0": 5}},
            dest="D", capacity={"road": 10})
        self.assertEqual(res["status"], "infeasible")
        self.assertEqual(res["assignments"], [])

    def test_single_commodity_dijkstra_fallback(self):
        edges = [
            ("S0", "M0", "road", 2, 5, 0.1, False),
            ("M0", "D", "road", 2, 5, 0.1, False),
            ("S0", "D", "sea", 9, 2, 0.2, False),
        ]
        commodities = [Commodity("c", "N", 1, ("S0",), priority=1, dest="D")]
        kwargs = dict(edges=edges, stock={"N": {"S0": 5}}, dest="D",
                      capacity={"road": 10, "sea": 10})
        bf = brute_force_optimum(commodities, **kwargs)
        got = solve_multi_commodity(commodities, prefer_ortools=False, **kwargs)
        self.assertEqual(got["status"], "optimal")
        self.assertEqual(got["objective"], bf["objective"])


class OptimizerV2HardConstraintTests(unittest.TestCase):
    def test_restricted_edge_never_selected(self):
        edges = [
            ("S", "D", "road", 1, 1, 0.0, True),
            ("S", "D", "sea", 9, 9, 0.0, False),
        ]
        res = solve_multi_commodity(
            [Commodity("c", "N", 1, ("S",), dest="D")],
            edges=edges, stock={"N": {"S": 5}}, dest="D",
            capacity={"road": 10, "sea": 10})
        self.assertEqual(res["status"], "optimal")
        self.assertEqual(res["assignments"][0]["hours"], 9)

    def test_blocked_intermediate_never_selected(self):
        edges = [
            ("S", "M", "road", 1, 1, 0.0, False),
            ("M", "D", "road", 1, 1, 0.0, False),
            ("S", "D", "sea", 9, 9, 0.0, False),
        ]
        res = solve_multi_commodity(
            [Commodity("c", "N", 1, ("S",), dest="D")],
            blocked={"M"}, edges=edges, stock={"N": {"S": 5}}, dest="D",
            capacity={"road": 10, "sea": 10})
        self.assertEqual(res["status"], "optimal")
        self.assertNotIn("M", res["assignments"][0]["path"])


if __name__ == "__main__":
    unittest.main()
