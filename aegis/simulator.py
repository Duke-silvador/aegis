"""Simulator: independently re-verifies each option (no restricted edges, stock real, nodes not blocked)."""
from .simdata import EDGES, STOCK

def verify(option, blocked):
    restricted = {(a, b) for a, b, _, _, _, _, rs in EDGES if rs}
    problems = [f"crosses restricted zone {a}->{b}" for a, b in zip(option["path"], option["path"][1:]) if (a, b) in restricted]
    if set(option["path"]) & blocked: problems.append("uses blocked node")
    if STOCK[option["niin"]].get(option["warehouse"], 0) < option["qty"]: problems.append("insufficient stock")
    return {"passed": not problems, "problems": problems}

def simulate_all(options, blocked, audit):
    out = []
    for o in options:
        v = verify(o, blocked)
        audit.record("simulator", "verify", {"label": o["label"], **v})
        if v["passed"]: out.append({**o, "verified": True})
    return out
