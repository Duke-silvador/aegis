# Architecture (v0.1)
| Module | Role | Status |
|---|---|---|
| simdata.py | Synthetic nodes, routes, stock, BOM, platforms, poisoned events | DONE |
| guardian.py | Schema/range checks, source trust, injection patterns | DONE (rule-based) |
| threat_monitor.py | Normalize validated events into disruptions | DONE |
| impact.py | Manifest -> NIIN -> BOM -> days of supply per platform | DONE (simple demand model) |
| solver.py | Dijkstra + hard constraints, 3 options (FASTEST/SAFEST/BALANCED) | DONE (pure Python) |
| simulator.py | Independent re-verification of every option | DONE |
| audit.py | Hash-chained log, tamper detection | DONE |
| orchestrator.py | Runs pipeline, human gate | DONE (plain Python, no LangGraph yet) |
