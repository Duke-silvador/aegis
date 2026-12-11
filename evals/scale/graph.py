"""Synthetic large-scale network generator for the B5 scale benchmark.

Builds a deterministic layered DAG (default 521 nodes / 2041 arcs) with modes,
hours, cost, risk and restricted arcs. A non-restricted backbone guarantees a
feasible route from a stocked source to the destination.
"""
from __future__ import annotations

import random

MODES = ("sea", "air", "road")


def build_network(seed=20261209, layers=40, width=13, fanout=4):
    rng = random.Random(seed)
    layer_nodes = []
    for layer in range(layers):
        layer_nodes.append([f"L{layer:02d}N{i:02d}" for i in range(width)])
    dest = "DEST"
    sources = tuple(layer_nodes[0])

    # Backbone: node 0 in every layer, connected to the next layer's node 0.
    backbone = set()
    for layer in range(layers - 1):
        backbone.add((layer_nodes[layer][0], layer_nodes[layer + 1][0]))

    edges = []
    seen = set()

    def add(a, b, restricted):
        if (a, b) in seen:
            return
        seen.add((a, b))
        edges.append((
            a, b, rng.choice(MODES), rng.randint(1, 9),
            rng.randint(1, 50), round(rng.uniform(0.0, 0.6), 3), restricted,
        ))

    for layer in range(layers - 1):
        nxt = layer_nodes[layer + 1]
        for node in layer_nodes[layer]:
            for target in rng.sample(nxt, k=min(fanout, len(nxt))):
                restricted = (node, target) not in backbone and rng.random() < 0.05
                add(node, target, restricted)
        # Guarantee the backbone edge even if random sampling missed it.
        add(layer_nodes[layer][0], layer_nodes[layer + 1][0], False)

    for node in layer_nodes[-1]:
        add(node, dest, False)

    stock = {"BENCH": {source: 10 for source in sources}}
    capacity = {"sea": 1000, "air": 1000, "road": 1000}
    nodes = [n for layer in layer_nodes for n in layer] + [dest]
    return {
        "nodes": nodes,
        "edges": edges,
        "stock": stock,
        "dest": dest,
        "capacity": capacity,
        "layers": layers,
        "width": width,
    }


if __name__ == "__main__":
    net = build_network()
    print(f"nodes={len(net['nodes'])} edges={len(net['edges'])}")
