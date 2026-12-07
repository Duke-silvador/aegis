"""Threat Monitor: normalizes validated events into disruptions."""
def to_disruptions(clean_events, audit, threshold=0.3):
    out = [{"id": e["id"], "node": e["node"], "type": e["type"], "severity": e["severity"], "trust": e["trust"]}
           for e in clean_events if e["severity"] >= threshold]
    audit.record("threat_monitor", "disruptions", out)
    return out
