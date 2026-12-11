# TASKS

Rule: keep `python -m unittest discover -s tests -t .` green; add tests for new code; do not weaken hard constraints; commit per task.

## Status

| Task | Status | Notes |
|---|---|---|
| 1. AGENTS.md, README Windows fix, requirements | DONE | Baseline repo initialized; stdlib core preserved. |
| T1. OR-Tools backend in solver | DONE | `plan_ortools()` CP-SAT + Dijkstra fallback. OR-Tools tests skip if package missing. |
| T3. Mission Priority agent | DONE | `aegis/priority.py` weights time/risk by priority; scoring only. |
| T4. Transport Capacity agent | DONE | `aegis/capacity.py` + `MODE_CAPACITY`; hard constraint in solver. |
| T5. Substitution agent | DONE | `aegis/substitution.py`; alternate NIIN labeled `SUBSTITUTE-*`. |
| T6. Intel Fusion | DONE | `aegis/fusion.py`; dedupe per node/type, noisy-or confidence. |
| T7. Robust optimization | DONE | `aegis/robust.py`; seeded Monte Carlo expected/P90/success; ranking. |
| T8. Persistence | DONE | SQLite + versioned SQL migrations in `aegis/migrations/`; simdata seed. |
| T2. Dashboard | DONE | FastAPI + plain HTML/JS SPA; approve/reject/audit endpoints; simulator re-verification before approval; offline inline-SVG route map with restricted arcs, blocked nodes, and option comparison (no external tiles; data only from authenticated `/api/state`). |
| T10. Red-team suite + SECURITY | DONE | 25+ cases in `tests/test_redteam.py`; guardian hardened; `docs/SECURITY.md`. |
| 11. Live weather feed | DONE (optional) | Open-Meteo (no key), cache, offline fallback; mocked HTTP tests. |
| T9. LLM explainer | DONE | Deterministic template default; optional Ollama/Anthropic; display-only. |
| T11. Docker + CI | DONE | Dockerfile/compose/CI added; compose config validated; image build not runtime-verified in this session. |
| 14. Final polish | DONE | README/ARCHITECTURE/TASKS/LICENSE updated; limitations documented. |
| S1–S8 hardening | DONE | Signed-audit mode/pinned key, independent simulator checks, dev-admin reset, read auth, double-decision guards, shared two-person core, single-worker guard, doc alignment. |
| Auth/RBAC for dashboard | DONE | JWT roles on `/api/state` and `/api/audit` (`viewer/planner/approver/auditor/admin`); `approver/admin` for decisions; dev-only admin reset. See `aegis/auth.py`, `api/main.py`. |
| SBOM + dependency scanning in CI | DONE | CycloneDX SBOM, Hadolint, Trivy, and cosign workflow in `.github/workflows/ci.yml`; see `docs/SUPPLY-CHAIN.md`. |

## Remaining / future (not required now)
- Enterprise IdP/SSO/MFA and object-level authorization (demo JWT roles only).
- Real signed/provenanced feeds (SKIPPED: synthetic demo).
- Postgres/PostGIS/Neo4j/K8s (SKIPPED: optional, not needed for prototype).
- Full OR-Tools runtime in CI image (SKIPPED: package optional; fallback tested).
