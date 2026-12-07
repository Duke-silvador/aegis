"""Impact Analyst: manifest -> NIIN -> BOM -> platforms running out of spares (days of supply)."""
from .simdata import BOM, PLATFORMS, INBOUND_MANIFEST, CATALOG

def analyze(disruptions, audit, horizon_days=30):
    blocked = {d["node"] for d in disruptions if d["severity"] >= 0.7}
    hit = [m for m in INBOUND_MANIFEST if blocked & set(m["route"])]
    report = []
    for m in hit:
        for plat, parts in BOM.items():
            if m["niin"] not in parts: continue
            p = PLATFORMS[plat]
            onhand = p["onhand"].get(m["niin"], 0)
            daily = parts[m["niin"]] * p["fleet"] * p["burn_per_day"] / 10
            dos = onhand / daily if daily else float("inf")
            report.append({"platform": plat, "priority": p["priority"], "niin": m["niin"],
                           "part": CATALOG[m["niin"]]["name"], "shipment": m["shipment"], "qty_needed": m["qty"],
                           "days_of_supply": round(dos, 1), "critical": dos < horizon_days})
    report.sort(key=lambda r: (r["priority"], r["days_of_supply"]))
    audit.record("impact_analyst", "impact", {"blocked_nodes": sorted(blocked), "rows": len(report)})
    return {"blocked_nodes": sorted(blocked), "affected": report}
