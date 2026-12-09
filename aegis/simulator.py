"""Simulator: independently re-verifies each option against the world model.
Checks: every leg exists and is not restricted, path starts at the warehouse and ends at
the destination, claimed hours/cost match the edge totals, mode capacity, blocked nodes,
and stock. No solver output is trusted."""
from .simdata import EDGES, STOCK, DESTINATION, MODE_CAPACITY

TOLERANCE = 0.01


def _edge_index():
    idx = {}
    for a, b, mode, h, c, r, restricted in EDGES:
        idx.setdefault((a, b), []).append(
            {"mode": mode, "hours": h, "cost_k": c, "risk": r, "restricted": restricted}
        )
    return idx


_EDGES_BY_PAIR = _edge_index()


def verify(option, blocked, mode_capacity=None):
    problems = []
    caps = mode_capacity or MODE_CAPACITY
    path = option.get("path")
    if not isinstance(path, list) or not path:
        return {"passed": False, "problems": ["missing or invalid path"]}

    qty = option.get("qty")
    if isinstance(qty, bool) or not isinstance(qty, (int, float)):
        problems.append("invalid qty")
        qty = None

    warehouse = option.get("warehouse")
    if path[0] != warehouse:
        problems.append(f"path starts at {path[0]} but warehouse is {warehouse}")
    if path[-1] != DESTINATION:
        problems.append(f"path ends at {path[-1]} but destination is {DESTINATION}")

    hits = set(path) & set(blocked)
    if hits:
        problems.append("uses blocked node: " + ", ".join(sorted(hits)))

    total_hours = 0.0
    total_cost = 0.0
    for a, b in zip(path, path[1:]):
        candidates = _EDGES_BY_PAIR.get((a, b), [])
        if not candidates:
            problems.append(f"path leg {a}->{b} does not exist in EDGES")
            continue
        usable = [e for e in candidates if not e["restricted"]]
        if not usable:
            problems.append(f"crosses restricted zone {a}->{b}")
            continue
        edge = usable[0]
        total_hours += edge["hours"]
        total_cost += edge["cost_k"]
        if qty is not None:
            cap = caps.get(edge["mode"], 0)
            if qty > cap:
                problems.append(
                    f"leg {a}->{b} mode {edge['mode']} capacity exceeded ({qty} > {cap})"
                )

    if qty is not None:
        niin = option.get("niin")
        if STOCK.get(niin, {}).get(warehouse, 0) < qty:
            problems.append("insufficient stock")

    if "hours" not in option:
        problems.append("missing claimed hours")
    else:
        try:
            claimed = float(option["hours"])
        except (TypeError, ValueError):
            problems.append("invalid claimed hours")
        else:
            if abs(claimed - total_hours) > TOLERANCE:
                problems.append(f"claimed hours {claimed} != summed {round(total_hours, 3)}")

    if "cost_k" not in option:
        problems.append("missing claimed cost_k")
    else:
        try:
            claimed = float(option["cost_k"])
        except (TypeError, ValueError):
            problems.append("invalid claimed cost_k")
        else:
            if abs(claimed - total_cost) > TOLERANCE:
                problems.append(f"claimed cost_k {claimed} != summed {round(total_cost, 3)}")

    return {"passed": not problems, "problems": problems}


def simulate_all(options, blocked, audit):
    out = []
    for o in options:
        v = verify(o, blocked)
        audit.record("simulator", "verify", {"label": o["label"], **v})
        if v["passed"]:
            out.append({**o, "verified": True})
    return out
