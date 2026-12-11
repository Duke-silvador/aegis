# Architecture (v0.2, synthetic prototype)

## Pipeline
```mermaid
flowchart TD
    E[Inbound events / optional feeds] --> G[Guardian]
    G -->|accepted| F[Intel Fusion]
    G -->|rejected| A[Audit Log]
    F --> T[Threat Monitor]
    T --> I[Impact Analyst]
    I --> P[Mission Priority]
    P --> O[Solver: Dijkstra / OR-Tools CP-SAT]
    O --> C[Capacity constraint]
    C --> SUB[Substitution agent]
    SUB --> SIM[Simulator re-verification]
    SIM --> ROB[Robust Monte Carlo ranking]
    ROB --> UI[Dashboard / CLI]
    UI --> H{Human officer}
    H -->|Approve verified option| A
    H -->|Reject| A
    X[LLM Explainer] -. display only .-> UI
    A --> DB[(SQLite)]
```

## Modules
| Module | Role | Status |
|---|---|---|
| `simdata.py` | Synthetic nodes/routes/stock/BOM/platforms/manifest/events, node coords | DONE |
| `guardian.py` | Schema/range/trust checks, Unicode normalization, injection patterns, length limits, duplicate replay rejection | DONE |
| `fusion.py` | Dedupe per node/type, noisy-or confidence score | DONE |
| `threat_monitor.py` | Normalize validated/fused events into disruptions | DONE |
| `impact.py` | Manifest -> NIIN -> BOM -> days of supply / criticality | DONE |
| `priority.py` | Priority-weighted solver objectives (scoring only) | DONE |
| `solver.py` | Dijkstra + optional OR-Tools CP-SAT; hard constraints (restricted/blocked/capacity) | DONE |
| `capacity.py` | Mode capacity hard-constraint helpers/data | DONE |
| `substitution.py` | Alternate NIIN when primary infeasible; labels SUBSTITUTE-* | DONE |
| `simulator.py` | Independent re-verification of options | DONE |
| `robust.py` | Seeded Monte Carlo expected/P90 hours and success probability | DONE |
| `audit.py` | SHA-256 hash-chained audit log, tamper detection, JSONL dump | DONE |
| `persistence.py` | SQLite + versioned SQL migrations, seed from simdata | DONE |
| `orchestrator.py` | Runs pipeline; human gate; no automatic order changes | DONE |
| `explain.py` | Display-only briefing (mock default, optional Ollama/Anthropic) | DONE |
| `feeds/open_meteo.py` | Optional live weather (no key), cache, offline fallback | DONE |
| `api/main.py` | FastAPI dashboard API + SPA; authenticated `/api/state` includes offline map data (synthetic coords, restricted flags, blocked nodes) | DONE |

## Hard safety invariants
- Restricted/blocked/capacity-infeasible edges are never selectable.
- Solver/optimizer is code, not LLM.
- Explainer output is display-only and cannot affect plans/orders.
- Only human approval records `APPROVED`, and approval re-verifies via simulator.
- Every inbound event passes Guardian before use.
