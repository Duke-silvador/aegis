"""Guard the dashboard map layout.

The map used to project raw lat/lon, which collapsed several nodes onto the
same point and clipped the easternmost node/label. The layout is now hand-tuned
in ``aegis.simdata.NODE_LAYOUT`` (fictional drawing coordinates in the SVG
viewBox). These tests keep every node inside a padded viewBox and guarantee a
readable minimum separation, so a future coordinate edit cannot silently
recreate the overlap.
"""
import math
import unittest

from aegis.simdata import (
    MAP_MIN_NODE_DISTANCE,
    MAP_PADDING,
    MAP_VIEWBOX_H,
    MAP_VIEWBOX_W,
    NODES,
    NODE_LAYOUT,
)

try:
    from api.main import _map_payload
    HAS_API = True
except Exception:  # fastapi optional in this environment
    HAS_API = False


def _assert_inside(testcase, x, y, label):
    testcase.assertGreaterEqual(x, MAP_PADDING, f"{label} x inside left padding")
    testcase.assertLessEqual(x, MAP_VIEWBOX_W - MAP_PADDING, f"{label} x inside right padding")
    testcase.assertGreaterEqual(y, MAP_PADDING, f"{label} y inside top padding")
    testcase.assertLessEqual(y, MAP_VIEWBOX_H - MAP_PADDING, f"{label} y inside bottom padding")


def _assert_separated(testcase, positions):
    items = list(positions.items())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            (a, (ax, ay)), (b, (bx, by)) = items[i], items[j]
            distance = math.dist((ax, ay), (bx, by))
            testcase.assertGreaterEqual(
                distance, MAP_MIN_NODE_DISTANCE,
                f"{a} and {b} are {distance:.1f}px apart (min {MAP_MIN_NODE_DISTANCE})",
            )


class MapLayoutSourceTests(unittest.TestCase):
    def test_every_node_has_layout_coordinates(self):
        self.assertEqual(set(NODE_LAYOUT), set(NODES))

    def test_layout_coordinates_fit_viewbox_with_padding(self):
        for node_id, (x, y) in NODE_LAYOUT.items():
            _assert_inside(self, x, y, node_id)

    def test_layout_nodes_are_separated(self):
        _assert_separated(self, NODE_LAYOUT)


@unittest.skipUnless(HAS_API, "api.main import requires fastapi")
class MapPayloadLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        payload = _map_payload([])
        cls.nodes = {n["id"]: n for n in payload["nodes"]}

    def test_payload_exposes_layout_coordinates(self):
        self.assertEqual(set(self.nodes), set(NODES))
        for node_id, node in self.nodes.items():
            self.assertIn("x", node, node_id)
            self.assertIn("y", node, node_id)
            self.assertEqual((node["x"], node["y"]), NODE_LAYOUT[node_id], node_id)

    def test_payload_nodes_fit_viewbox_with_padding(self):
        for node_id, node in self.nodes.items():
            _assert_inside(self, node["x"], node["y"], node_id)

    def test_payload_nodes_are_separated(self):
        _assert_separated(self, {nid: (n["x"], n["y"]) for nid, n in self.nodes.items()})


if __name__ == "__main__":
    unittest.main()
