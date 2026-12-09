# Wargame Scenarios (Synthetic)

All data here is **synthetic/fictional**. These are reproducible decision-aid
wargames, not operational plans. Each YAML file in `evals/scenarios/` describes
inbound events and the observable outcomes the pipeline must produce.

Run them:

```bash
python -m evals.scenarios.runner
```

The runner forces the stdlib Dijkstra planner for reproducibility on machines
without OR-Tools; both planner backends are covered separately by the Hypothesis
property tests. Exit code is non-zero if any scenario fails. CI runs the same
runner and `tests/test_scenarios.py`.

## Scenarios

| Scenario | Setup | Expected observable outcome |
|---|---|---|
| `single_port_cyberattack` | PORT_X ransomware, severity 0.9 | PORT_X blocked; SHP-100/SHP-101 impacted; 014567890 lot (qty 10) cannot use air (cap 8) and substitutes to 015550001; SHP-101 routes via PORT_Y. |
| `strait_closure` | PORT_Y closed, severity 0.8 | PORT_Y blocked; SHP-102 reroutes via AIR_2; restricted PORT_Y->PORT_Z / PORT_Z->FOB_NORTH never used. |
| `two_simultaneous_attacks` | PORT_X and AIR_2 attacked, 0.9 each | Both nodes blocked; SHP-100 substitutes to 015550001; SHP-101 moves by sea via PORT_Y. |
| `poisoned_feed_during_disruption` | Real PORT_X attack + trusted injection + untrusted post | Guardian accepts only the real event (1 accepted, 2 rejected); only PORT_X is blocked. |
| `stock_out_needing_substitution` | PORT_X and DEPOT_B blocked | Primary 014567890 stock stranded (DEPOT_C has 6 < 10); alternate 015550001 selected; substitution audited. |
| `link_outage_during_approval` | PORT_Y closure + PORT_Z link outage (0.5) | PORT_Y blocked, PORT_Z remains usable; SHP-102 plan approved by two distinct actors; audit chain valid. |
| `restricted_route_avoidance` | PORT_X and PORT_Y blocked | SHP-101/SHP-102 move by air; SHP-100 (qty 10) has no feasible option; no restricted arc appears in any option. |
| `destination_threat` | FOB_NORTH attacked, 0.95 | Destination blocked; no plan is returned for any affected shipment. |
| `weather_delay_no_block` | PORT_Y swell, severity 0.4 | Disruption recorded, but below the 0.7 block threshold: nothing blocked, nothing impacted. |
| `replay_and_tamper_flood` | Valid attack + duplicate id + injection + severity 7.0 | 1 accepted, 3 rejected (replay, untrusted/injection, out-of-range); only PORT_X blocked; every rejection audited. |

## Why these outcomes are trustworthy

- Blocked nodes are derived only from validated, fused events at or above the
  0.7 severity threshold; a 0.4 weather event must not remove capacity.
- Guardian rejects prompt injection, untrusted sources, replay/duplicate ids,
  and out-of-range severities before any agent sees the event.
- Restricted arcs and blocked nodes are removed from the routing graph, never
  softened into penalties; the runner re-verifies every returned option with
  `aegis.simulator.verify`.
- Approvals go through the shared two-person core; the audit hash chain is
  re-verified at the end of each scenario.
- The runner never executes an order on its own: it only exercises the human
  approval gate.
