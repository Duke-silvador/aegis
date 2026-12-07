import unittest
from unittest import mock
from aegis.solver import plan, plan_dijkstra, plan_ortools, OBJECTIVES
from aegis.simdata import EDGES, STOCK, DESTINATION

RESTRICTED = {(a, b) for a, b, _, _, _, _, rs in EDGES if rs}


def _assert_valid_options(test, options, blocked, niin="014567890", qty=5):
    test.assertTrue(options)
    for o in options:
        test.assertIn(o["label"], OBJECTIVES)
        test.assertEqual(o["niin"], niin)
        test.assertEqual(o["qty"], qty)
        test.assertGreaterEqual(STOCK[niin].get(o["warehouse"], 0), qty)
        test.assertNotIn(o["warehouse"], blocked)
        test.assertEqual(o["path"][0], o["warehouse"])
        test.assertEqual(o["path"][-1], DESTINATION)
        test.assertNotIn(True, [n in blocked for n in o["path"]])
        for a, b in zip(o["path"], o["path"][1:]):
            test.assertNotIn((a, b), RESTRICTED)
            # edge must exist in allowed graph
            allowed = any(xa == a and xb == b and not rs and a not in blocked and b not in blocked
                          for xa, xb, *_m, rs in EDGES)
            test.assertTrue(allowed, (a, b))


class SolverDijkstraTests(unittest.TestCase):
    def test_no_restricted_or_blocked(self):
        blocked = {"PORT_X", "AIR_1"}
        opts = plan_dijkstra("014567890", 5, blocked)
        _assert_valid_options(self, opts, blocked)

    def test_feasibility_respects_stock(self):
        # only DEPOT_C has 6 for this niin, DEPOT_B has 12
        opts = plan_dijkstra("014567890", 7, set())
        self.assertTrue(opts)
        for o in opts:
            self.assertGreaterEqual(STOCK["014567890"][o["warehouse"]], 7)

    def test_no_options_when_impossible(self):
        # block destination? block all paths by blocking intermediates
        blocked = {"PORT_X", "PORT_Y", "AIR_1", "AIR_2", "FOB_NORTH"}
        opts = plan_dijkstra("014567890", 5, blocked)
        self.assertEqual(opts, [])


class SolverOrtoolsTests(unittest.TestCase):
    def test_no_restricted_or_blocked(self):
        try:
            import ortools  # noqa: F401
        except ImportError:
            self.skipTest("ortools not installed")
        blocked = {"PORT_X", "AIR_1"}
        opts = plan_ortools("014567890", 5, blocked)
        _assert_valid_options(self, opts, blocked)

    def test_feasibility(self):
        try:
            import ortools  # noqa: F401
        except ImportError:
            self.skipTest("ortools not installed")
        opts = plan_ortools("014567890", 7, set())
        self.assertTrue(opts)
        for o in opts:
            self.assertGreaterEqual(STOCK["014567890"][o["warehouse"]], 7)


class SolverFallbackTests(unittest.TestCase):
    def test_plan_falls_back_when_ortools_missing(self):
        real_import = __builtins__.__import__ if hasattr(__builtins__, '__import__') else __import__
        def fake_import(name, *a, **k):
            if name.startswith("ortools"):
                raise ImportError("mocked missing ortools")
            return real_import(name, *a, **k)
        with mock.patch("builtins.__import__", side_effect=fake_import):
            opts = plan("014567890", 5, {"PORT_X"})
        _assert_valid_options(self, opts, {"PORT_X"})

    def test_plan_default_works(self):
        opts = plan("014567890", 5, {"PORT_X"})
        _assert_valid_options(self, opts, {"PORT_X"})
