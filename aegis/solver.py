"""Route + warehouse optimizer. HARD constraints: restricted zones and blocked nodes are never used.
Pure-Python Dijkstra is the default/fallback. Optional OR-Tools CP-SAT backend (plan_ortools)."""
import heapq
from .simdata import EDGES, STOCK, DESTINATION, MODE_CAPACITY

OBJECTIVES = {"FASTEST": (1.0, 0.02, 0.1), "SAFEST": (0.1, 0.02, 3.0), "BALANCED": (0.5, 0.05, 1.0)}  # hours, cost_k, risk
BIG_M = 10**6


def _mode_ok(mode, qty, mode_capacity=None):
    cap = (mode_capacity or MODE_CAPACITY).get(mode, 0)
    return qty is None or qty <= cap


def _graph(blocked, qty=None, mode_capacity=None):
    g = {}
    for a, b, mode, h, c, r, restricted in EDGES:
        if restricted or a in blocked or b in blocked: continue   # HARD constraint
        if not _mode_ok(mode, qty, mode_capacity): continue       # HARD capacity constraint
        g.setdefault(a, []).append((b, mode, h, c, r))
    return g


def _score(w, h, c, r): return w[0] * h + w[1] * c + w[2] * r * 10


def shortest(src, dst, blocked, w, qty=None, mode_capacity=None):
    g = _graph(blocked, qty=qty, mode_capacity=mode_capacity)
    pq, done = [(0.0, src, [src], [], 0, 0)], set()
    while pq:
        s, n, path, risks, hrs, cost = heapq.heappop(pq)
        if n in done: continue
        done.add(n)
        if n == dst:
            surv = 1.0
            for r in risks: surv *= 1 - r
            return {"path": path, "hours": hrs, "cost_k": cost, "risk": round(1 - surv, 3)}
        for b, mode, h, c, r in g.get(n, []):
            if b not in done:
                heapq.heappush(pq, (s + _score(w, h, c, r), b, path + [b], risks + [r], hrs + h, cost + c))
    return None


def _feasible_edges(blocked, qty=None, mode_capacity=None):
    """Edges allowed by hard constraints (restricted/blocked/capacity)."""
    return [(a, b, mode, h, c, r) for a, b, mode, h, c, r, restricted in EDGES
            if not restricted and a not in blocked and b not in blocked and _mode_ok(mode, qty, mode_capacity)]


def _feasible_warehouses(niin, qty, blocked):
    return [wh for wh, q in STOCK.get(niin, {}).items() if q >= qty and wh not in blocked]


def plan_dijkstra(niin, qty, blocked, dest=DESTINATION, objectives=None, stock=None, mode_capacity=None):
    """Up to 3 distinct, stock-feasible options (one per objective) using Dijkstra."""
    objectives = objectives or OBJECTIVES
    stock = stock or STOCK
    options, seen = [], set()
    for name, w in objectives.items():
        best = None
        for wh, q in stock.get(niin, {}).items():
            if q < qty or wh in blocked: continue
            r = shortest(wh, dest, blocked, w, qty=qty, mode_capacity=mode_capacity)
            if r:
                sc = _score(w, r["hours"], r["cost_k"], r["risk"])
                if best is None or sc < best[0]: best = (sc, wh, r)
        if best and (best[1], tuple(best[2]["path"])) not in seen:
            seen.add((best[1], tuple(best[2]["path"])))
            options.append({"label": name, "warehouse": best[1], "niin": niin, "qty": qty, **best[2]})
    return options


def plan_ortools(niin, qty, blocked, dest=DESTINATION, objectives=None, stock=None, mode_capacity=None):
    """OR-Tools CP-SAT backend. Selects warehouse + route minimizing weighted objective.
    HARD constraints: restricted/blocked/capacity-infeasible edges are excluded from the model.
    Raises ImportError if ortools is not installed."""
    from ortools.sat.python import cp_model  # type: ignore

    objectives = objectives or OBJECTIVES
    stock = stock or STOCK
    edges = _feasible_edges(blocked, qty=qty, mode_capacity=mode_capacity)
    warehouses = [wh for wh, q in stock.get(niin, {}).items() if q >= qty and wh not in blocked]
    if not warehouses or not edges:
        return []
    nodes = sorted(set([a for a, *_ in edges] + [b for _, b, *_ in edges] + warehouses + [dest]))
    node_idx = {n: i for i, n in enumerate(nodes)}

    options, seen = [], set()
    for name, w in objectives.items():
        model = cp_model.CpModel()
        # edge selection vars
        x = {}
        for i, (a, b, mode, h, c, r) in enumerate(edges):
            x[i] = model.NewBoolVar(f"e{i}")
        # warehouse selection vars
        y = {wh: model.NewBoolVar(f"wh_{node_idx.get(wh,0)}_{wh}") for wh in warehouses}
        model.Add(sum(y.values()) == 1)

        # flow conservation
        for n in nodes:
            out = [x[i] for i, (a, b, *_r) in enumerate(edges) if a == n]
            inc = [x[i] for i, (a, b, *_r) in enumerate(edges) if b == n]
            if n == dest:
                # destination receives exactly 1 from chosen path (unless dest is also a warehouse, not in our data)
                model.Add(sum(inc) - sum(out) == 1)
            elif n in y:
                # if selected as warehouse, net outflow 1; else 0
                model.Add(sum(out) - sum(inc) == y[n])
            else:
                model.Add(sum(out) - sum(inc) == 0)

        # prevent trivial 2-cycles on same undirected pair (optional tightening)
        # objective: weighted hours/cost/risk
        # scale to integers for CP-SAT
        scale = 1000
        terms = []
        for i, (a, b, mode, h, c, r) in enumerate(edges):
            coeff = int(round(_score(w, h, c, r) * scale))
            terms.append(coeff * x[i])
        model.Minimize(sum(terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 5.0
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            continue
        chosen_wh = [wh for wh, var in y.items() if solver.Value(var) == 1]
        if not chosen_wh:
            continue
        wh = chosen_wh[0]
        # reconstruct path
        adj = {}
        for i, (a, b, mode, h, c, r) in enumerate(edges):
            if solver.Value(x[i]) == 1:
                adj.setdefault(a, []).append((b, h, c, r))
        path = [wh]
        hrs = cost = 0.0
        risks = []
        cur = wh
        seen_nodes = {cur}
        for _ in range(len(edges) + 1):
            if cur == dest:
                break
            nxts = adj.get(cur, [])
            if not nxts:
                break
            b, h, c, r = nxts[0]
            path.append(b); hrs += h; cost += c; risks.append(r)
            if b in seen_nodes:
                break
            seen_nodes.add(b); cur = b
        if cur != dest:
            continue
        surv = 1.0
        for r in risks: surv *= 1 - r
        res = {"path": path, "hours": hrs, "cost_k": cost, "risk": round(1 - surv, 3)}
        key = (wh, tuple(path))
        if key not in seen:
            seen.add(key)
            options.append({"label": name, "warehouse": wh, "niin": niin, "qty": qty, **res})
    return options


def plan(niin, qty, blocked, dest=DESTINATION, objectives=None, stock=None, prefer_ortools=True, mode_capacity=None):
    """Up to 3 distinct, stock-feasible options (one per objective).
    Uses OR-Tools CP-SAT when available (prefer_ortools=True), else Dijkstra fallback."""
    if prefer_ortools:
        try:
            return plan_ortools(niin, qty, blocked, dest=dest, objectives=objectives, stock=stock, mode_capacity=mode_capacity)
        except ImportError:
            pass
    return plan_dijkstra(niin, qty, blocked, dest=dest, objectives=objectives, stock=stock, mode_capacity=mode_capacity)
