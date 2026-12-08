# BLOCKERS

- **System Python 3.14 FastAPI/Starlette mismatch (resolved in clean venv):** The machine's global Python 3.14 site-packages had incompatible `fastapi/starlette` (`Router.__init__() got unexpected keyword argument 'on_startup'`). Verified fix: use a clean Python 3.12/3.13 venv and install `requirements-optional.txt`. In the clean venv (Python 3.12.10, fastapi 0.165.2, starlette 1.10.0) all 78 tests pass with 0 skips.
- **OR-Tools (resolved):** `ortools` is installed in the clean venv (`9.15.6755`) and `plan_ortools` tests pass. Dijkstra fallback remains available.
- **Docker (verified):** `docker compose config` validates; `docker compose up --build -d` built and started successfully; `/api/state` returned `audit_valid=true`; stack was brought down with `docker compose down -v`.
- **Screenshot not captured:** No Playwright/headless browser (msedge/chrome) was available in this environment to capture `docs/screenshot.png`.
