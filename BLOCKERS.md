# BLOCKERS

- **FastAPI/Starlette version mismatch on this machine (Python 3.14):** `fastapi` import fails with `Router.__init__() got an unexpected keyword argument 'on_startup'` due to incompatible installed fastapi/starlette versions in the user site-packages. API code (`api/main.py`) and TestClient tests (`tests/test_api.py`) are implemented, but API tests skip on this broken env. Fix by using a clean venv with compatible versions: `pip install -r requirements-optional.txt`.
- **OR-Tools not installed in this environment:** `plan_ortools` is implemented and tests skip when ortools is absent; Dijkstra fallback is tested and used.
- **Docker not fully runtime-verified:** Docker 29.8.2 is installed and `docker compose config` validates the compose file, but `docker compose up --build` was not executed in this session (image pull/build time/network). Files are provided (`Dockerfile`, `docker-compose.yml`, `.dockerignore`).
