# PROGRESS

## Task 1 - AGENTS.md, Windows README, requirements
- Files changed: `AGENTS.md` (new), `README.md` (Windows-friendly commands), `requirements.txt` (new), `requirements-optional.txt` (new), `.gitignore` (expanded), `PROGRESS.md` (new), `BLOCKERS.md` (new)
- Tests: 6 passed (`python -m unittest discover -s tests -t .`)
- Decisions: Kept core stdlib-only; added optional requirements file for later tasks (ortools/fastapi/uvicorn/httpx). Did not remove pre-existing nested `aegis-log/` skeleton; ignored it in `.gitignore`.

## Task 2 (T1) - OR-Tools backend in solver
- Files changed: `aegis/solver.py` (added plan_dijkstra, plan_ortools CP-SAT/MILP, plan() tries OR-Tools then falls back; hard constraints excluded from graph/model), `tests/test_solver.py` (new)
- Tests: 13 passed, 2 skipped (OR-Tools not installed in env) (`python -m unittest discover -s tests -t .`)
- Decisions: CP-SAT model selects one feasible warehouse + path with flow conservation; restricted/blocked edges never added to model. plan() keeps backward-compatible signature and accepts optional objectives/stock/prefer_ortools. Dijkstra remains default fallback on ImportError.
