# PROGRESS

## Task 1 - AGENTS.md, Windows README, requirements
- Files changed: `AGENTS.md` (new), `README.md` (Windows-friendly commands), `requirements.txt` (new), `requirements-optional.txt` (new), `.gitignore` (expanded), `PROGRESS.md` (new), `BLOCKERS.md` (new)
- Tests: 6 passed (`python -m unittest discover -s tests -t .`)
- Decisions: Kept core stdlib-only; added optional requirements file for later tasks (ortools/fastapi/uvicorn/httpx). Did not remove pre-existing nested `aegis-log/` skeleton; ignored it in `.gitignore`.
