"""Intel Fusion: dedupe events per node and combine source trust into a confidence score.
Deterministic, no external services."""
from collections import defaultdict


def _combine_trust(trusts):
    # noisy-or: confidence that at least one report is valid
    p = 1.0
    for t in trusts:
        p *= (1 - max(0.0, min(1.0, float(t))))
    return round(1 - p, 4)


def fuse_events(clean_events):
    """Group validated events by node, dedupe, combine trust into confidence.
    Returns fused events (one per node+type) preserving the highest-severity detail."""
    groups = defaultdict(list)
    for e in clean_events:
        key = (e.get("node"), e.get("type"))
        groups[key].append(e)
    fused = []
    for (node, etype), items in groups.items():
        trusts = [it.get("trust", 0.5) for it in items]
        sev = max(float(it.get("severity", 0)) for it in items)
        conf = _combine_trust(trusts)
        # keep representative event (highest severity, then highest trust)
        rep = sorted(items, key=lambda x: (float(x.get("severity", 0)), float(x.get("trust", 0))), reverse=True)[0]
        fused.append({
            "id": "+".join(it.get("id", "?") for it in items),
            "ids": [it.get("id") for it in items],
            "node": node,
            "type": etype,
            "severity": sev,
            "trust": round(max(trusts), 4),
            "confidence": conf,
            "sources": [it.get("source") for it in items],
            "detail": rep.get("detail", ""),
            "event_count": len(items),
        })
    return fused
