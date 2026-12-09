"""B2: property-based invariants for BOTH solver backends.

For random layered worlds (edges, restricted arcs, blocked nodes, per-mode
capacity, per-source stock, quantity) every option returned by either backend
must satisfy the hard constraints, and the independent simulator must verify it.
When the instance is infeasible, no option may be returned.
"""
import unittest
from contextlib import contextmanager
from unittest import mock

from hypothesis import HealthCheck, given, settings, strategies as st

import aegis.simulator as simulator
import aegis.solver as solver

MODES = ("road", "sea", "air")
DEST = "D"


def _pair_index(edges):
    idx = {}
    for a, b, mode, h, c, r, restricted in edges:
        idx.setdefault((a, b), []).append(
            {"mode": mode, "hours": h, "cost_k": c, "risk": r, "restricted": restricted}
        )
    return idx


@contextmanager
def fake_world(edges, stock):
    """Point solver + simulator globals at one random world."""
    with mock.patch.multiple(
        solver, EDGES=edges, STOCK=stock, DESTINATION=DEST
    ), mock.patch.multiple(
        simulator,
        EDGES=edges,
        STOCK=stock,
        DESTINATION=DEST,
        _EDGES_BY_PAIR=_pair_index(edges),
    ):
        yield


@st.composite
def random_world(draw):
    n_src = draw(st.integers(1, 2))
    n_mid = draw(st.integers(1, 3))
    sources = tuple(f"S{i}" for i in range(n_src))
    mids = tuple(f"M{i}" for i in range(n_mid))

    pairs = []
    for s in sources:
        for m in mids:
            if draw(st.booleans()):
                pairs.append((s, m))
    for m in mids:
        if draw(st.booleans()):
            pairs.append((m, DEST))
    for s in sources:
        if draw(st.booleans()):
            pairs.append((s, DEST))

    edges = []
    for a, b in pairs:
        edges.append((
            a,
            b,
            draw(st.sampled_from(MODES)),
            draw(st.integers(1, 9)),
            draw(st.integers(1, 40)),
            draw(st.floats(0.0, 0.8)),
            draw(st.booleans()),
        ))

    blockable = list(sources) + list(mids)
    blocked = set(draw(st.lists(
        st.sampled_from(blockable), max_size=min(2, len(blockable)), unique=True
    )))
    capacity = {mode: draw(st.integers(1, 10)) for mode in MODES}
    qty = draw(st.integers(1, 6))
    stock = {"N": {s: draw(st.integers(0, 6)) for s in sources}}
    return {
        "edges": edges,
        "blocked": blocked,
        "capacity": capacity,
        "stock": stock,
        "qty": qty,
        "sources": sources,
    }


def _feasible(world):
    qty = world["qty"]
    blocked = world["blocked"]
    capacity = world["capacity"]
    adj = {}
    for a, b, mode, _h, _c, _r, restricted in world["edges"]:
        if restricted or a in blocked or b in blocked:
            continue
        if qty > capacity.get(mode, 0):
            continue
        adj.setdefault(a, []).append(b)

    starts = [
        s for s in world["sources"]
        if s not in blocked and world["stock"]["N"].get(s, 0) >= qty
    ]
    frontier, seen = list(starts), set(starts)
    while frontier:
        node = frontier.pop()
        if node == DEST:
            return True
        for nxt in adj.get(node, []):
            if nxt not in seen:
                seen.add(nxt)
                frontier.append(nxt)
    return False


def _assert_sound(test, world, options):
    for option in options:
        result = simulator.verify(option, world["blocked"], world["capacity"])
        test.assertTrue(result["passed"], (result["problems"], option, world))
        test.assertEqual(option["path"][0], option["warehouse"])
        test.assertEqual(option["path"][-1], DEST)
        test.assertFalse(set(option["path"]) & world["blocked"])
        test.assertGreaterEqual(
            world["stock"]["N"].get(option["warehouse"], 0), world["qty"]
        )
        for a, b in zip(option["path"], option["path"][1:]):
            legs = [e for e in world["edges"] if e[0] == a and e[1] == b]
            test.assertTrue(legs, (a, b, world))
            test.assertFalse(any(e[6] for e in legs), (a, b))


class DijkstraPropertyTests(unittest.TestCase):
    @settings(max_examples=200, deadline=None,
              suppress_health_check=[HealthCheck.too_slow])
    @given(world=random_world())
    def test_invariants(self, world):
        with fake_world(world["edges"], world["stock"]):
            options = solver.plan_dijkstra(
                "N", world["qty"], world["blocked"], dest=DEST,
                stock=world["stock"], mode_capacity=world["capacity"],
            )
            if _feasible(world):
                self.assertTrue(options, world)
            else:
                self.assertEqual(options, [], world)
            _assert_sound(self, world, options)


class OrtoolsPropertyTests(unittest.TestCase):
    @settings(max_examples=60, deadline=None,
              suppress_health_check=[HealthCheck.too_slow])
    @given(world=random_world())
    def test_invariants(self, world):
        try:
            import ortools  # noqa: F401
        except ImportError:
            self.skipTest("ortools not installed")
        with fake_world(world["edges"], world["stock"]):
            options = solver.plan_ortools(
                "N", world["qty"], world["blocked"], dest=DEST,
                stock=world["stock"], mode_capacity=world["capacity"],
            )
            if _feasible(world):
                self.assertTrue(options, world)
            else:
                self.assertEqual(options, [], world)
            _assert_sound(self, world, options)


if __name__ == "__main__":
    unittest.main()
