"""Route + warehouse optimizer. HARD constraints: restricted zones and blocked nodes are never used.
Pure-Python Dijkstra. TODO(OpenCode): add OR-Tools MILP backend behind the same plan() interface."""
import heapq
from .simdata import EDGES, STOCK, DESTINATION

OBJECTIVES = {"FASTEST": (1.0, 0.02, 0.1), "SAFEST": (0.1, 0.02, 3.0), "BALANCED": (0.5, 0.05, 1.0)}  # hours, cost_k, risk

def _graph(blocked):
    g = {}
    for a, b, mode, h, c, r, restricted in EDGES:
        if restricted or a in blocked or b in blocked: continue   # HARD constraint
        g.setdefault(a, []).append((b, mode, h, c, r))
    return g

def _score(w, h, c, r): return w[0] * h + w[1] * c + w[2] * r * 10

def shortest(src, dst, blocked, w):
    g = _graph(blocked)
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

def plan(niin, qty, blocked, dest=DESTINATION):
    """Up to 3 distinct, stock-feasible options (one per objective)."""
    options, seen = [], set()
    for name, w in OBJECTIVES.items():
        best = None
        for wh, q in STOCK.get(niin, {}).items():
            if q < qty or wh in blocked: continue
            r = shortest(wh, dest, blocked, w)
            if r:
                sc = _score(w, r["hours"], r["cost_k"], r["risk"])
                if best is None or sc < best[0]: best = (sc, wh, r)
        if best and (best[1], tuple(best[2]["path"])) not in seen:
            seen.add((best[1], tuple(best[2]["path"])))
            options.append({"label": name, "warehouse": best[1], "niin": niin, "qty": qty, **best[2]})
    return options
