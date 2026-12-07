"""Threat Monitor: normalizes validated/fused events into disruptions."""
def to_disruptions(events, audit, threshold=0.3):
    out = []
    for e in events:
        if e["severity"] < threshold:
            continue
        out.append({
            "id": e["id"],
            "node": e["node"],
            "type": e["type"],
            "severity": e["severity"],
            "trust": e.get("trust", 0.5),
            "confidence": e.get("confidence", e.get("trust", 0.5)),
            "sources": e.get("sources", [e.get("source")] if e.get("source") else []),
        })
    audit.record("threat_monitor", "disruptions", out)
    return out
