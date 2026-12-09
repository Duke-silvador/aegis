"""B3: wargame scenario runner.

Each ``evals/scenarios/*.yaml`` describes synthetic inbound events and the
observable outcomes the pipeline must produce: Guardian verdicts, blocked
nodes, affected shipments, substitution, approval results and audit integrity.

The runner forces the stdlib Dijkstra planner so results are reproducible on
machines without OR-Tools (both planner backends are covered separately by the
Hypothesis property tests in ``tests/test_property_solver.py``).

Run: ``python -m evals.scenarios.runner``
Exit code is non-zero if any scenario fails.
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest import mock

import yaml

from aegis import orchestrator, solver, simulator
from aegis.approvals import ApprovalError
from aegis.audit import AuditLog

SCENARIO_DIR = Path(__file__).resolve().parent


def _dijkstra_plan(niin, qty, blocked, dest=solver.DESTINATION, objectives=None,
                   stock=None, prefer_ortools=True, mode_capacity=None):
    return solver.plan_dijkstra(
        niin, qty, blocked, dest=dest, objectives=objectives, stock=stock,
        mode_capacity=mode_capacity,
    )


def load_scenarios(directory: Path | None = None):
    directory = Path(directory or SCENARIO_DIR)
    scenarios = []
    for path in sorted(directory.glob("*.yaml")):
        with path.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        data.setdefault("id", path.stem)
        data["_path"] = str(path)
        scenarios.append(data)
    return scenarios


def _actor_spec(spec):
    return list(spec.get("actors") or ["alice", "bob"])


def evaluate(scenario):
    """Run one scenario. Returns (passed, checks) where checks are (name, ok, detail)."""
    expect = scenario.get("expect") or {}
    audit = AuditLog()
    with mock.patch.object(solver, "plan", _dijkstra_plan):
        result = orchestrator.run(events=scenario["events"], audit=audit)

    checks = []

    def check(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    guardian = [e for e in audit.entries if e["agent"] == "guardian"]
    accepted = [e for e in guardian if e["action"] == "accepted"]
    rejected = [e for e in guardian if e["action"] == "REJECTED"]

    if "guardian_accepted" in expect:
        check("guardian_accepted", len(accepted) == expect["guardian_accepted"],
              f"{len(accepted)} != {expect['guardian_accepted']}")
    if "guardian_rejected" in expect:
        check("guardian_rejected", len(rejected) == expect["guardian_rejected"],
              f"{len(rejected)} != {expect['guardian_rejected']}")

    disruption_nodes = sorted({d["node"] for d in result["disruptions"]})
    if "disruption_nodes" in expect:
        check("disruption_nodes", disruption_nodes == sorted(expect["disruption_nodes"]),
              f"{disruption_nodes} != {sorted(expect['disruption_nodes'])}")

    blocked = sorted(result["impact"]["blocked_nodes"])
    if "blocked_nodes" in expect:
        check("blocked_nodes", blocked == sorted(expect["blocked_nodes"]),
              f"{blocked} != {sorted(expect['blocked_nodes'])}")

    affected = sorted({row["shipment"] for row in result["impact"]["affected"]})
    if "affected_shipments" in expect:
        check("affected_shipments", affected == sorted(expect["affected_shipments"]),
              f"{affected} != {sorted(expect['affected_shipments'])}")

    plans_present = sorted(s for s, opts in result["plans"].items() if opts)
    if "plans_present" in expect:
        check("plans_present", plans_present == sorted(expect["plans_present"]),
              f"{plans_present} != {sorted(expect['plans_present'])}")
    if "plans_absent" in expect:
        missing = [s for s in expect["plans_absent"] if result["plans"].get(s)]
        check("plans_absent", not missing, f"unexpected plans for {missing}")

    substitutions = {
        e["data"]["shipment"]: e["data"]["used_niin"]
        for e in audit.entries if e["action"] == "substitute_selected"
    }
    for shipment, used in (expect.get("substitutions") or {}).items():
        check(f"substitution:{shipment}", substitutions.get(shipment) == used,
              f"{substitutions.get(shipment)} != {used}")

    # Every returned option must independently verify against the blocked set.
    invalid = []
    for shipment, opts in result["plans"].items():
        for opt in opts:
            verdict = simulator.verify(opt, set(blocked))
            if not verdict["passed"]:
                invalid.append((shipment, opt.get("label"), verdict["problems"]))
    check("all_options_verify", not invalid, str(invalid))

    gate = result["approval_gate"]
    approval_errors = []
    for spec in expect.get("approvals") or []:
        shipment = spec["shipment"]
        opts = result["plans"].get(shipment) or []
        if not opts:
            approval_errors.append(f"{shipment}: no options to decide")
            continue
        index = spec.get("option_index", 0)
        decision = spec.get("decision", "approve")
        actors = _actor_spec(spec)
        try:
            if decision == "approve":
                for actor in actors:
                    gate.approve(shipment, index, opts, actor, spec.get("role", "approver"))
            else:
                gate.reject(shipment, spec.get("reason", "scenario reject"), actors[0])
        except ApprovalError as exc:  # pragma: no cover - surfaced as a failed check
            approval_errors.append(f"{shipment}: {exc.status_code} {exc.detail}")
    check("approvals_executed", not approval_errors, str(approval_errors))

    if "approved_shipments" in expect:
        got = sorted(gate.approved)
        check("approved_shipments", got == sorted(expect["approved_shipments"]),
              f"{got} != {sorted(expect['approved_shipments'])}")
    if "rejected_shipments" in expect:
        got = sorted(gate.rejected)
        check("rejected_shipments", got == sorted(expect["rejected_shipments"]),
              f"{got} != {sorted(expect['rejected_shipments'])}")

    if expect.get("audit_chain_valid"):
        check("audit_chain_valid", audit.verify(), "audit.verify() returned False")

    actions = {e["action"] for e in audit.entries}
    for action in expect.get("audit_actions_include") or []:
        check(f"audit:{action}", action in actions)

    passed = all(ok for _name, ok, _detail in checks)
    return passed, checks


def run_all(directory: Path | None = None):
    results = []
    for scenario in load_scenarios(directory):
        passed, checks = evaluate(scenario)
        results.append((scenario, passed, checks))
    return results


def _print_table(results):
    name_width = max([len(str(s.get("id", ""))) for s, _p, _c in results] + [8])
    header = f"{'SCENARIO'.ljust(name_width)}  RESULT  CHECKS"
    print(header)
    print("-" * len(header))
    for scenario, passed, checks in results:
        failed = [c for c in checks if not c[1]]
        status = "PASS" if passed else "FAIL"
        detail = ""
        if failed:
            detail = " | ".join(f"{n}: {d}" for n, _ok, d in failed)
        print(f"{str(scenario.get('id', '')).ljust(name_width)}  {status:<6}  "
              f"{len(checks) - len(failed)}/{len(checks)}"
              + (f"  -> {detail}" if detail else ""))


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    directory = Path(argv[0]) if argv else SCENARIO_DIR
    results = run_all(directory)
    _print_table(results)
    failed = [s.get("id") for s, passed, _c in results if not passed]
    print()
    print(f"{len(results) - len(failed)}/{len(results)} scenarios passed")
    if failed:
        print("failed:", ", ".join(str(f) for f in failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
