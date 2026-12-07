"""Transport Capacity agent: enforces mode/vehicle capacity as a hard constraint.
If a route leg cannot carry the requested qty, that edge is not usable."""
from .simdata import MODE_CAPACITY


def mode_can_carry(mode, qty, mode_capacity=None):
    cap = (mode_capacity or MODE_CAPACITY).get(mode, 0)
    return qty <= cap


def allowed_edge_for_qty(edge, qty, blocked, mode_capacity=None):
    """edge = (a,b,mode,h,c,r,restricted)"""
    a, b, mode, h, c, r, restricted = edge
    if restricted or a in blocked or b in blocked:
        return False
    return mode_can_carry(mode, qty, mode_capacity=mode_capacity)
