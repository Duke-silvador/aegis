"""Mission Priority agent: adjusts solver objective weights based on platform priority.
Priority 1 = most urgent. This only influences option scoring; hard constraints remain absolute."""
from .simdata import PLATFORMS

# multiplier per priority level (1 highest). Higher priority increases urgency on time/risk.
PRIORITY_MULTIPLIERS = {1: 1.5, 2: 1.0, 3: 0.75}


def priority_for_platform(platform):
    return PLATFORMS.get(platform, {}).get("priority", 3)


def priority_for_shipment(shipment, impact_rows):
    """Return highest urgency (lowest numeric priority) among affected rows for this shipment."""
    pri = [r.get("priority", 3) for r in impact_rows if r.get("shipment") == shipment]
    return min(pri) if pri else 3


def weighted_objectives(base_objectives, priority):
    """Return objectives scaled by mission priority. Does not change hard constraints."""
    mult = PRIORITY_MULTIPLIERS.get(priority, 1.0)
    out = {}
    for name, (th, tc, tr) in base_objectives.items():
        # urgent missions weight time and risk more; cost weight stays stable
        out[name] = (round(th * mult, 6), tc, round(tr * mult, 6))
    return out
