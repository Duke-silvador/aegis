"""Substitution agent: suggests alternate NIINs when primary stock is insufficient.
Uses CATALOG alt_niin. Substituted options are labeled with SUBSTITUTE-*."""
from .simdata import CATALOG, STOCK
from . import solver


def _total_available(niin, blocked, stock=None):
    stock = stock or STOCK
    return sum(q for wh, q in stock.get(niin, {}).items() if wh not in blocked)


def plan_with_substitution(niin, qty, blocked, dest=None, objectives=None, stock=None, mode_capacity=None, prefer_ortools=True):
    """Try primary NIIN; if no feasible plan, try alternates from CATALOG.
    Returns (options, used_niin, substituted)."""
    dest = dest or solver.DESTINATION
    stock = stock or STOCK
    # primary
    primary = solver.plan(niin, qty, blocked, dest=dest, objectives=objectives, stock=stock,
                          prefer_ortools=prefer_ortools, mode_capacity=mode_capacity)
    if primary:
        return primary, niin, False
    # alternates
    for alt in CATALOG.get(niin, {}).get("alt_niin", []):
        if _total_available(alt, blocked, stock=stock) < qty:
            continue
        opts = solver.plan(alt, qty, blocked, dest=dest, objectives=objectives, stock=stock,
                           prefer_ortools=prefer_ortools, mode_capacity=mode_capacity)
        if opts:
            tagged = []
            for o in opts:
                tagged.append({**o, "label": f"SUBSTITUTE-{o['label']}", "substituted_for": niin, "niin": alt})
            return tagged, alt, True
    return [], niin, False
