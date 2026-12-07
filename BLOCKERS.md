# BLOCKERS

- **FastAPI/Starlette version mismatch on this machine (Python 3.14):** `fastapi` import fails with `Router.__init__() got an unexpected keyword argument 'on_startup'` due to incompatible installed fastapi/starlette versions in the user site-packages. API code (`api/main.py`) and TestClient tests (`tests/test_api.py`) are implemented, but API tests skip on this broken env. Fix by using a clean venv with compatible versions: `pip install -r requirements-optional.txt`.
- **OR-Tools not installed in this environment:** `plan_ortools` is implemented and tests skip when ortools is absent; Dijkstra fallback is tested and used.
- **Docker not verified:** Docker CLI not checked/built in this session; `docker compose up` config is provided but not runtime-verified here.
