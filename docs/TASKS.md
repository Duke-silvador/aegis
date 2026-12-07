# TASKS FOR OPENCODE (in priority order)
Rule for every task: keep `python3 -m unittest discover -s tests -t .` green; add tests for new code; do not weaken hard constraints; commit per task.

## Phase 1 - Core upgrades
T1. **OR-Tools backend** in `aegis/solver.py`: implement `plan_ortools()` (MILP/CP-SAT: choose warehouse + route, min weighted time/cost/risk, restricted edges forbidden, stock capacity constraint). Keep `plan()` as fallback if ortools is missing. Test: both backends give no restricted edges and same feasibility.
T2. **Dashboard**: FastAPI app `api/main.py` (+ simple HTML/Next.js page) showing disruptions, affected platforms, top-3 options per shipment, Approve button -> POST /approve. Approval must write to audit log.
T3. **Mission Priority agent** `aegis/priority.py`: weight platforms by priority in solver objective.
T4. **Transport Capacity agent** `aegis/capacity.py`: add vessel/aircraft capacity to simdata and as constraint in solver.
T5. **Substitution agent** `aegis/substitution.py`: use CATALOG alt_niin to suggest alternates when primary stock is insufficient.
T6. **Intel Fusion** `aegis/fusion.py`: dedupe events per node, combine source trust into a confidence score.

## Phase 2 - Robustness
T7. Robust/stochastic optimization: scenario sampling over risk and delay, report worst-case and expected values.
T8. Persistence: SQLite (then PostgreSQL) for stock/BOM/audit; Alembic migrations.
T9. LLM layer (Claude API or Ollama) ONLY for explanations/summaries for the officer; LLM output must never feed the solver or orders. Key from env var.
T10. Red-team test suite: 20+ injection/tampering cases; add OWASP LLM Top 10 mapping doc.
T11. Dockerfile + docker-compose + GitHub Actions CI (tests on every push).

## Phase 3 - Optional stack (from the tech list; add only if time)
Guardrails (NeMo/Guardrails AI), OpenTelemetry tracing, Redis/queue for live feeds, PostGIS/H3 for geo-restricted zones, Neo4j for BOM graph, RAGAS/DeepEval for evaluating LLM text, Kubernetes manifests (K3s).
