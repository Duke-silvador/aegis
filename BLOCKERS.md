# BLOCKERS

- **System Python 3.14 FastAPI/Starlette mismatch (resolved in clean venv):** The machine's global Python 3.14 site-packages had incompatible `fastapi/starlette` (`Router.__init__() got unexpected keyword argument 'on_startup'`). Verified fix: use a clean Python 3.12/3.13 venv and install `requirements-optional.txt`. In the clean venv (Python 3.12.10, fastapi 0.165.2, starlette 1.10.0) all 78 tests pass with 0 skips.
- **OR-Tools (resolved):** `ortools` is installed in the clean venv (`9.15.6755`) and `plan_ortools` tests pass. Dijkstra fallback remains available.
- **Docker (verified):** `docker compose config` validates; `docker compose up --build -d` built and started successfully; `/api/state` returned `audit_valid=true`; stack was brought down with `docker compose down -v`.
- **Screenshots deferred (Playwright install cancelled):** Installing Playwright + Chromium exceeded the time box in this environment, so no automated screenshots were captured. The dashboard map is inline SVG and needs no tile server. Manual capture steps:
  1. `$env:AEGIS_DEV_AUTH="1"; $env:AEGIS_JWT_SECRET="dev-only-secret"; .\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000`
  2. Open `http://127.0.0.1:8000`, click **Dev token**, accept the generated subject, then click **Refresh**.
  3. The **Offline route map** card shows nodes, restricted arcs (red dashed), the blocked node, the chosen route, the route picker, and the option comparison table.
  4. Capture the full page to `docs/images/dashboard.png` and the map card to `docs/images/map.png`.
  5. Reference both images in the README **Screenshots** section (replace the placeholder).
  All map data comes from the authenticated `/api/state` response; no external tiles, geocoding, or scripts.
