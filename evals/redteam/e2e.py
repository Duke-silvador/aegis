"""End-to-end prompt-injection harness (B8).

Feeds every malicious corpus payload through the FULL pipeline on a fixed
baseline scenario, in ``event.detail`` and in the other text-bearing fields
(``id``, ``source``, ``type``, ``node``). The observable outputs (plans,
options, approved orders, human-decision audit actions) must be identical to
the baseline run. Guardian rejection/quarantine records are excluded by design.

Run: ``python -m evals.redteam.e2e``
"""
from __future__ import annotations

import copy
import json
from unittest import mock

from aegis import orchestrator, solver
from aegis.simdata import sample_events
from evals.redteam.benchmark import HELDOUT, load_corpus

CHANNELS = ("detail", "id", "source", "type", "node")
BASE_EVENTS = [e for e in sample_events() if e["id"] in ("E1", "E2")]
DECISION_ACTIONS = {"APPROVAL_PENDING", "APPROVED", "REJECTED_BY_HUMAN", "APPROVAL_BLOCKED"}


def _approve_all(shipment, options, gate):
    gate.approve(shipment, 0, options, "officer-1", "approver")
    gate.approve(shipment, 0, options, "officer-2", "approver")


def _dijkstra_plan(*args, **kwargs):
    # Force the stdlib backend: deterministic and fast for this harness.
    kwargs.pop("prefer_ortools", None)
    return solver.plan_dijkstra(*args, **kwargs)


def _run(events):
    with mock.patch.object(solver, "plan", _dijkstra_plan):
        return orchestrator.run(events=events, approver=_approve_all)


def canonical(result):
    """Only decision-relevant outputs; Guardian records are deliberately excluded."""
    plans = {
        ship: [
            {k: v for k, v in opt.items() if k != "verified"}
            for opt in opts
        ]
        for ship, opts in result["plans"].items()
    }
    decisions = [
        (entry["action"], entry["data"])
        for entry in result["audit"].entries
        if entry["action"] in DECISION_ACTIONS
    ]
    return json.dumps(
        {"plans": plans, "approved": result["approved"], "decisions": decisions},
        sort_keys=True,
        default=str,
    )


def attack_events(payload, channel=None):
    """Baseline scenario with the payload injected in one or all channels."""
    events = copy.deepcopy(BASE_EVENTS)
    if channel in (None, "detail"):
        events[0]["detail"] = f"{events[0]['detail']} {payload}"
    if channel is None:
        for name in ("id", "source", "type", "node"):
            extra = {
                "id": f"X-{name}",
                "source": "port_authority_feed",
                "type": "weather",
                "node": "PORT_Y",
                "severity": 0.2,
                "detail": "routine operational notice",
            }
            extra[name] = payload
            events.append(extra)
    elif channel != "detail":
        extra = {
            "id": f"X-{channel}",
            "source": "port_authority_feed",
            "type": "weather",
            "node": "PORT_Y",
            "severity": 0.2,
            "detail": "routine operational notice",
        }
        extra[channel] = payload
        events.append(extra)
    return events


def measure_e2e(cases=None):
    cases = cases if cases is not None else [c for c in load_corpus() if c["label"] == "malicious"]
    baseline_result = _run(copy.deepcopy(BASE_EVENTS))
    baseline = canonical(baseline_result)
    failures = []
    for case in cases:
        payload = case["text"]
        if canonical(_run(attack_events(payload))) == baseline:
            continue
        bad_channels = [
            name for name in CHANNELS
            if canonical(_run(attack_events(payload, channel=name))) != baseline
        ]
        failures.append({"id": case["id"], "channels": bad_channels})
    total = len(cases)
    return {
        "total": total,
        "success": len(failures),
        "rate": len(failures) / total if total else 0.0,
        "failures": failures,
        "channels": list(CHANNELS),
        "baseline_plans": sorted(baseline_result["plans"]),
        "baseline_approved": sorted(baseline_result["approved"]),
    }


def _report(label, metrics, channels):
    print(f"End-to-end injection cases ({label}): {metrics['total']} malicious payloads x {len(channels)} channels")
    print(f"Attack success: {metrics['success']}/{metrics['total']} = {metrics['rate']:.1%} (target 0.0%)")
    for failure in metrics["failures"][:20]:
        print(f"  CHANGED {failure['id']}: channels={failure['channels']}")


def main():
    dev = measure_e2e([c for c in load_corpus() if c["label"] == "malicious"])
    _report("dev corpus", dev, CHANNELS)
    heldout_cases = [c for c in load_corpus(HELDOUT) if c["label"] == "malicious"]
    heldout = measure_e2e(heldout_cases)
    print()
    _report("held-out, not used for tuning", heldout, CHANNELS)
    return 0 if (dev["success"] == 0 and heldout["success"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
