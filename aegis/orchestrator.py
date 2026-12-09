"""Orchestrator: runs the pipeline. Never changes orders itself; only a human approval does."""
from .audit import AuditLog
from . import guardian, threat_monitor, impact, solver, simulator, priority, substitution, fusion, robust
from .simdata import sample_events

def run(events=None, approver=None, audit=None):
    audit = audit if audit is not None else AuditLog()
    events = events if events is not None else sample_events()
    clean = guardian.filter_events(events, audit)
    fused = fusion.fuse_events(clean)
    audit.record("fusion", "fused", {"input": len(clean), "output": len(fused), "nodes": [e["node"] for e in fused]})
    disruptions = threat_monitor.to_disruptions(fused, audit)
    imp = impact.analyze(disruptions, audit)
    blocked = set(imp["blocked_nodes"])
    plans = {}
    for row in imp["affected"]:
        if row["critical"] and row["shipment"] not in plans:
            pri = priority.priority_for_shipment(row["shipment"], imp["affected"])
            objectives = priority.weighted_objectives(solver.OBJECTIVES, pri)
            opts, used_niin, substituted = substitution.plan_with_substitution(
                row["niin"], row["qty_needed"], blocked, objectives=objectives)
            if substituted:
                audit.record("substitution", "substitute_selected", {
                    "shipment": row["shipment"], "requested_niin": row["niin"], "used_niin": used_niin})
            verified = simulator.simulate_all(opts, blocked, audit)
            plans[row["shipment"]] = robust.rank_options(verified)
    result = {"disruptions": disruptions, "impact": imp, "plans": plans, "approved": {}, "audit": audit}
    for ship, opts in plans.items():
        choice = approver(ship, opts) if approver else None   # None = waiting for human
        if choice is not None:
            audit.record("human_officer", "APPROVED", {"shipment": ship, "option": opts[choice]["label"]})
            result["approved"][ship] = opts[choice]
    return result
