"""Multi-commodity, time-expanded route optimizer (B1).

Design:
- Hard constraints stay hard: restricted arcs and arcs touching blocked nodes are
  never added to the model.
- Time-expanded layers model travel time and per-commodity delivery windows.
- Several NIINs share vehicle capacity on the same physical arc.
- Mission priority scales each commodity's weighted (hours, cost, risk) objective.
- ``brute_force_optimum`` is an independent reference for small instances.
- If OR-Tools is missing, a time-expanded Dijkstra handles a single commodity;
  multi-commodity returns ``status="unavailable"`` rather than guessing.
"""
from __future__ import annotations

import heapq
import itertools
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from .simdata import DESTINATION, EDGES, MODE_CAPACITY, STOCK

SCALE = 1000
DEFAULT_WEIGHTS = (1.0, 0.02, 3.0)  # hours, cost_k, risk*10
PRIORITY_WEIGHT = {1: 4.0, 2: 2.0, 3: 1.0}


@dataclass(frozen=True)
class Commodity:
    id: str
    niin: str
    qty: int
    sources: tuple[str, ...]
    priority: int = 2
    window: tuple[int, int] | None = None
    dest: str | None = None


def _priority_weight(priority: int) -> float:
    return PRIORITY_WEIGHT.get(int(priority), 1.0)


def _edge_coeff(edge, priority_weight: float, weights) -> int:
    _a, _b, _mode, h, c, r, _restricted = edge
    score = weights[0] * h + weights[1] * c + weights[2] * r * 10
    return int(round(priority_weight * SCALE * score))


def _prepare(commodities, blocked, edges, capacity, stock, dest):
    blocked = set(blocked or [])
    edges = list(EDGES if edges is None else edges)
    capacity = dict(MODE_CAPACITY if capacity is None else capacity)
    stock = STOCK if stock is None else stock
    problem_dest = dest or DESTINATION
    prepared = []
    for comm in commodities:
        target = comm.dest or problem_dest
        sources = tuple(
            s for s in comm.sources
            if s not in blocked and stock.get(comm.niin, {}).get(s, 0) >= comm.qty
        )
        prepared.append((comm, target, sources))
    return blocked, edges, capacity, stock, problem_dest, prepared


def _allowed_edges(edges, blocked):
    out = []
    for idx, edge in enumerate(edges):
        a, b, _mode, _h, _c, _r, restricted = edge
        if restricted or a in blocked or b in blocked:
            continue
        out.append((idx, edge))
    return out


def _horizon(edges, allowed, commodities):
    max_h = max((edge[3] for _, edge in allowed), default=1)
    nodes = {edge[0] for _, edge in allowed} | {edge[1] for _, edge in allowed}
    latest = [c.window[1] for c in commodities if c.window]
    return max([0, max_h * max(1, len(nodes) - 1)] + latest)


def _empty(status, reason=None, scale=SCALE):
    return {"status": status, "objective": None, "objective_value": None,
            "assignments": [], "scale": scale, "reason": reason}


def _assignment(comm, target, source, path, hours, cost, risk, arrival, edge_count,
                modes=None, edge_ids=None):
    return {
        "commodity": comm.id, "label": comm.id, "warehouse": source,
        "niin": comm.niin, "qty": comm.qty, "path": path,
        "modes": list(modes or []),
        "edge_ids": list(edge_ids or []),
        "hours": hours, "cost_k": round(cost, 6), "risk": round(risk, 3),
        "arrival": arrival, "priority": comm.priority,
        "window": list(comm.window) if comm.window else None,
        "dest": target, "edges": edge_count,
    }


def solve_multi_commodity(commodities, *, blocked=None, edges=None, capacity=None,
                          stock=None, dest=None, weights=None, time_limit=10.0,
                          prefer_ortools=True):
    weights = weights or DEFAULT_WEIGHTS
    blocked, edges, capacity, stock, problem_dest, prepared = _prepare(
        commodities, blocked, edges, capacity, stock, dest)
    if not commodities:
        return {**_empty("optimal"), "objective": 0, "objective_value": 0.0}
    for _comm, _target, sources in prepared:
        if not sources:
            return _empty("infeasible", "no feasible source")
    if prefer_ortools:
        try:
            return _solve_cpsat(prepared, edges, capacity, blocked,
                                problem_dest, weights, time_limit)
        except ImportError:
            pass
    if len(commodities) == 1:
        return _fallback_single(prepared, edges, capacity, blocked,
                                problem_dest, weights)
    return _empty("unavailable", "OR-Tools required for multi-commodity")


def _solve_cpsat(prepared, edges, capacity, blocked, problem_dest, weights, time_limit):
    from ortools.sat.python import cp_model  # type: ignore

    allowed = _allowed_edges(edges, blocked)
    if not allowed:
        return _empty("infeasible", "no allowed arcs")
    horizon = _horizon(edges, allowed, [p[0] for p in prepared])
    if horizon < 0:
        return _empty("infeasible", "negative horizon")

    model = cp_model.CpModel()
    x = []          # per commodity: {(edge_idx, t): var}
    y = []          # per commodity: {source: var}
    out_vars = []   # per commodity: {(node, t): [(edge_idx, b, h, c, r, var)]}

    for ci, (comm, target, sources) in enumerate(prepared):
        xc, yc = {}, {}
        out_map = defaultdict(list)
        for edge_idx, edge in allowed:
            a, b, mode, h, c, r, _restricted = edge
            for t in range(0, horizon - h + 1):
                if b == target and comm.window is not None:
                    lo, hi = comm.window
                    if not (lo <= t + h <= hi):
                        continue
                var = model.NewBoolVar(f"x{ci}_{edge_idx}_{t}")
                xc[(edge_idx, t)] = var
                out_map[(a, t)].append((edge_idx, b, h, c, r, var))
        yc = {s: model.NewBoolVar(f"y{ci}_{s}") for s in sources}
        model.Add(sum(yc.values()) == 1)

        in_map = defaultdict(list)
        for (edge_idx, t) in xc:
            a, b, mode, h, c, r, _restricted = edges[edge_idx]
            in_map[(b, t + h)].append(xc[(edge_idx, t)])

        for (n, t) in set(out_map) | set(in_map):
            out_terms = [v for (*_rest, v) in out_map.get((n, t), [])]
            in_terms = in_map.get((n, t), [])
            if n == target:
                if out_terms:
                    model.Add(sum(out_terms) == 0)
            elif t == 0 and n in yc:
                model.Add(sum(out_terms) - sum(in_terms) == yc[n])
            else:
                model.Add(sum(out_terms) - sum(in_terms) == 0)

        arrivals = [v for (*_rest, v) in out_map.get((target, 0), [])]
        # Collect all arcs that end at the target, regardless of start time.
        arrivals = []
        for (edge_idx, t), var in xc.items():
            a, b, mode, h, c, r, _restricted = edges[edge_idx]
            if b == target and t + h <= horizon:
                arrivals.append(var)
        model.Add(sum(arrivals) == 1)
        x.append(xc)
        y.append(yc)
        out_vars.append(out_map)

    # Vehicle capacity is shared on a physical arc across all commodities/times.
    for edge_idx, edge in allowed:
        mode = edge[2]
        cap = capacity.get(mode, 0)
        terms = []
        for ci, comm in enumerate([p[0] for p in prepared]):
            for (eidx, _t), var in x[ci].items():
                if eidx == edge_idx:
                    terms.append(comm.qty * var)
        if terms:
            model.Add(sum(terms) <= cap)

    objective_terms = []
    for ci, (comm, _target, _sources) in enumerate(prepared):
        pw = _priority_weight(comm.priority)
        for (edge_idx, _t), var in x[ci].items():
            objective_terms.append(_edge_coeff(edges[edge_idx], pw, weights) * var)
    model.Minimize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit)
    status = solver.Solve(model)
    if status == cp_model.INFEASIBLE:
        return _empty("infeasible", "model infeasible")
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return _empty("unavailable", f"solver status {status}")

    assignments = []
    for ci, (comm, target, _sources) in enumerate(prepared):
        source = next(s for s, var in y[ci].items() if solver.Value(var) == 1)
        path, cur, t = [source], source, 0
        hours = 0
        cost = 0.0
        risks = []
        modes = []
        edge_ids = []
        edge_count = 0
        for _ in range(horizon + 2):
            if cur == target:
                break
            chosen = None
            for (edge_idx, b, h, c, r, var) in out_vars[ci].get((cur, t), []):
                if solver.Value(var) == 1:
                    chosen = (edge_idx, b, h, c, r)
                    break
            if chosen is None:
                break
            edge_idx, b, h, c, r = chosen
            path.append(b)
            modes.append(edges[edge_idx][2])
            edge_ids.append(edge_idx)
            hours += h
            cost += c
            risks.append(r)
            edge_count += 1
            cur, t = b, t + h
        if cur != target:
            return _empty("unavailable", "could not reconstruct path")
        surv = 1.0
        for r in risks:
            surv *= 1 - r
        assignments.append(_assignment(comm, target, source, path, hours, cost,
                                       round(1 - surv, 3), t, edge_count, modes,
                                       edge_ids))

    objective = int(round(solver.ObjectiveValue()))
    return {"status": "optimal" if status == cp_model.OPTIMAL else "feasible",
            "objective": objective, "objective_value": objective / SCALE,
            "assignments": assignments, "scale": SCALE, "reason": None}


def _fallback_single(prepared, edges, capacity, blocked, problem_dest, weights):
    """Time-expanded Dijkstra for one commodity (OR-Tools unavailable)."""
    comm, target, sources = prepared[0]
    allowed = _allowed_edges(edges, blocked)
    horizon = _horizon(edges, allowed, [comm])
    adj = defaultdict(list)
    for edge_idx, edge in allowed:
        a, b, mode, h, c, r, _restricted = edge
        if comm.qty > capacity.get(mode, 0):
            continue
        adj[a].append((b, h, c, r, edge_idx))

    pw = _priority_weight(comm.priority)
    dist = {}
    prev = {}
    pq = []
    for s in sources:
        dist[(s, 0)] = 0
        heapq.heappush(pq, (0, s, 0, s, 0, 0.0, ()))
    found = None
    while pq:
        d, n, t, source, hours, cost, risk_path = heapq.heappop(pq)
        if dist.get((n, t), float("inf")) < d:
            continue
        if n == target:
            if comm.window is None or comm.window[0] <= t <= comm.window[1]:
                found = (d, n, t, source, hours, cost, risk_path)
                break
        if t >= horizon:
            continue
        for (b, h, c, r, edge_idx) in adj.get(n, []):
            nt = t + h
            if nt > horizon:
                continue
            if b == target and comm.window is not None:
                if not (comm.window[0] <= nt <= comm.window[1]):
                    continue
            nd = d + _edge_coeff(edges[edge_idx], pw, weights)
            key = (b, nt)
            if nd < dist.get(key, float("inf")):
                dist[key] = nd
                prev[key] = (n, t, source, edge_idx)
                heapq.heappush(pq, (nd, b, nt, source, hours + h, cost + c,
                                    risk_path + (r,)))
    if found is None:
        return _empty("infeasible", "no route")
    d, n, t, source, hours, cost, risk_path = found
    # Reconstruct the physical path.
    path = [n]
    modes_rev = []
    edge_ids_rev = []
    cur = (n, t)
    while cur in prev:
        pn, pt, _src, eidx = prev[cur]
        modes_rev.append(edges[eidx][2])
        edge_ids_rev.append(eidx)
        path.append(pn)
        cur = (pn, pt)
    path.reverse()
    modes = list(reversed(modes_rev))
    edge_ids = list(reversed(edge_ids_rev))
    surv = 1.0
    for r in risk_path:
        surv *= 1 - r
    assignment = _assignment(comm, target, source, path, hours, cost,
                             round(1 - surv, 3), t, len(path) - 1, modes, edge_ids)
    return {"status": "optimal", "objective": d, "objective_value": d / SCALE,
            "assignments": [assignment], "scale": SCALE, "reason": None}


def _walk_candidates(comm, target, sources, edges, blocked, capacity, weights):
    """Enumerate simple physical paths and their objective cost (brute force)."""
    blocked = set(blocked)
    adj = defaultdict(list)
    for edge_idx, edge in enumerate(edges):
        a, b, mode, h, c, r, restricted = edge
        if restricted or a in blocked or b in blocked:
            continue
        adj[a].append((b, mode, h, c, r, edge_idx))

    pw = _priority_weight(comm.priority)
    out = []
    for source in sources:
        stack = [(source, (source,), 0, 0.0, 1.0, [], [], [])]
        while stack:
            node, visited, hours, cost, surv, edge_ids, risks, modes = stack.pop()
            if node == target:
                if comm.window is not None:
                    lo, hi = comm.window
                    if not (lo <= hours <= hi):
                        continue
                coeff = sum(_edge_coeff(edges[i], pw, weights) for i in edge_ids)
                out.append({
                    "warehouse": source, "path": list(visited),
                    "modes": list(modes),
                    "hours": hours, "cost_k": round(cost, 6),
                    "risk": round(1 - surv, 3), "arrival": hours,
                    "edge_ids": edge_ids, "coeff": coeff,
                })
                continue
            for (b, mode, h, c, r, edge_idx) in adj.get(node, []):
                if b in visited:
                    continue
                if comm.qty > capacity.get(mode, 0):
                    continue
                stack.append((b, visited + (b,), hours + h, cost + c,
                              surv * (1 - r), edge_ids + [edge_idx],
                              risks + [r], modes + [mode]))
    return out


def brute_force_optimum(commodities, *, blocked=None, edges=None, capacity=None,
                        stock=None, dest=None, weights=None):
    """Independent reference for small instances. Returns the same shape as solve."""
    weights = weights or DEFAULT_WEIGHTS
    blocked, edges, capacity, stock, problem_dest, prepared = _prepare(
        commodities, blocked, edges, capacity, stock, dest)
    if not commodities:
        return {**_empty("optimal"), "objective": 0, "objective_value": 0.0}
    candidates = []
    for comm, target, sources in prepared:
        if not sources:
            return _empty("infeasible", "no feasible source")
        cands = _walk_candidates(comm, target, sources, edges, blocked, capacity, weights)
        if not cands:
            return _empty("infeasible", "no path")
        candidates.append(cands)

    best = None
    for combo in itertools.product(*candidates):
        load = defaultdict(int)
        total = 0
        for comm, cand in zip([p[0] for p in prepared], combo):
            total += cand["coeff"]
            for edge_idx in cand["edge_ids"]:
                load[edge_idx] += comm.qty
        if any(load[i] > capacity.get(edges[i][2], 0) for i in load):
            continue
        if best is None or total < best[0]:
            best = (total, combo)
    if best is None:
        return _empty("infeasible", "capacity conflict")

    total, combo = best
    assignments = []
    for (comm, target, _sources), cand in zip(prepared, combo):
        assignments.append(_assignment(
            comm, target, cand["warehouse"], cand["path"], cand["hours"],
            cand["cost_k"], cand["risk"], cand["arrival"], len(cand["edge_ids"]),
            cand["modes"], cand["edge_ids"]))
    return {"status": "optimal", "objective": total, "objective_value": total / SCALE,
            "assignments": assignments, "scale": SCALE, "reason": None}
