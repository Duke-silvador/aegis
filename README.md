# AEGIS-LOG

![CI](https://github.com/Duke-silvador/aegis/actions/workflows/ci.yml/badge.svg)

**Autonomous Contested-Logistics & Supply Chain Resilience** — a synthetic multi-agent **prototype**.

> **All data is synthetic/fictional. This is not a real military system.** It is a software engineering demo of agent orchestration, hard-constraint planning, human approval, and tamper-evident audit logging.

**Test status (clean venv, Python 3.12):** 78 tests, 0 skipped, OK.

## What it does
AEGIS-LOG simulates a contested logistics scenario: disruptions hit supply nodes, the system evaluates impact on platforms/parts, proposes verified reroute options, and waits for a human officer to approve or reject. No action is executed automatically.

## Architecture

```mermaid
flowchart LR
    A[Raw events / feeds] --> G[Guardian\nvalidate + normalize + reject injection]
    G --> F[Intel Fusion\ndedupe + confidence]
    F --> T[Threat Monitor\nnormalized disruptions]
    T --> I[Impact Analyst\nmanifest -> NIIN -> BOM -> days of supply]
    I --> P[Mission Priority\nweight objectives]
    P --> S[Solver / Optimizer\nDijkstra or OR-Tools\nHARD constraints]
    S --> C[Transport Capacity\nmode/qty constraint]
    C --> X[Substitution Agent\nalt NIIN if needed]
    X --> R[Robustness Eval\nMonte Carlo P90 / success]
    R --> V[Simulator\nindependent re-verification]
    V --> H{Human Approval}
    H -->|Approve| L[Audit Log\nhash-chained]
    H -->|Reject| L
    L --> D[(SQLite persistence)]
    E[LLM Explainer\nDISPLAY ONLY] -. explains .-> H
```

## Features
- **Guardian**: Unicode normalization, zero-width stripping, length limits, schema/range checks, source trust, prompt-injection pattern detection, duplicate flood/replay rejection.
- **Intel Fusion**: dedupe per node/type, noisy-or confidence score.
- **Threat Monitor**: normalized disruptions with confidence.
- **Impact Analyst**: manifest → NIIN → BOM → platform days-of-supply / criticality.
- **Mission Priority**: priority-weighted objectives (scoring only).
- **Solver**: Dijkstra default + optional OR-Tools CP-SAT backend. Hard constraints: restricted zones, blocked nodes, and capacity-infeasible edges are excluded (never soft-penalized).
- **Transport Capacity**: per-mode qty capacity hard constraint.
- **Substitution**: alternate NIIN suggestion when primary stock/route is infeasible; labeled `SUBSTITUTE-*`.
- **Robustness**: seeded Monte Carlo delay/risk evaluation (expected hours, P90, success probability).
- **Simulator**: independent re-verification of every option (defense in depth).
- **Human approval gate**: only human approval records `APPROVED` in audit; API re-verifies before approval.
- **Audit log**: SHA-256 hash-chained, tamper-detectable, JSONL export.
- **SQLite persistence**: versioned SQL migrations, seeded from synthetic simdata.
- **Dashboard**: FastAPI + plain HTML/JS (no build step), dark/light mode, mobile-friendly.
- **Live weather (optional)**: Open-Meteo fetch (no API key), cached, offline fallback, still passes Guardian.
- **LLM explainer (optional)**: deterministic template by default; optional Anthropic/Ollama provider via env; display-only, sanitized, never feeds solver/orders.
- **Red-team tests**: 25+ adversarial cases; OWASP LLM Top 10 mapping in `docs/SECURITY.md`.

## Quickstart (Windows / Linux)

```powershell
# 1) Create a clean venv (Python 3.12 or 3.13 recommended; avoid 3.14 due to local FastAPI/Starlette incompatibility on some setups)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-optional.txt

# 2) Run tests (expected: 78 tests, 0 skipped)
python -m unittest discover -s tests -t . -v

# 3) Run CLI demo
python main.py            # interactive approval
python main.py --auto-wait

# 4) Run dashboard API
python -m uvicorn api.main:app --reload
# open http://127.0.0.1:8000
```

Linux/macOS: use `python3 -m venv .venv && source .venv/bin/activate` instead of the Windows activate command.

## Quickstart (Docker)

```bash
docker compose up --build
# open http://127.0.0.1:8000
```

## Environment variables (optional)

See `.env.example`. The app runs fully without any API key.

- `AEGIS_DB_PATH` — SQLite path (default `aegis.db`)
- `LLM_PROVIDER` — `mock` (default), `ollama`, or `anthropic`
- `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` — only if using Anthropic explainer
- `OLLAMA_HOST` / `OLLAMA_MODEL` — only if using Ollama explainer

## Project layout

```text
aegis/                  # core agents + solver + audit + persistence
  feeds/open_meteo.py   # optional live weather (no key)
  migrations/           # versioned SQLite migrations
api/                    # FastAPI dashboard + single-page UI
tests/                  # unit + red-team tests
docs/                   # architecture, decisions, tasks, security
main.py                 # CLI demo
```

## Honest limitations
- **Synthetic prototype, not a military system.** No real operational data, no classified inputs, no real-world command/control integration.
- **Rule-based security.** Prompt-injection detection is regex/normalization based and can be bypassed by novel attacks.
- **No production auth.** Dashboard has no authentication/authorization/RBAC.
- **No real provenance.** Feeds are not cryptographically signed.
- **Simple models.** Demand/readiness/risk models are intentionally simple and deterministic for demo purposes.
- **Dependency/environment sensitivity.** Use a clean Python 3.12/3.13 venv. On this machine, system Python 3.14 had a broken FastAPI/Starlette install; the clean venv resolves it.
- **Not for real decisions.** Outputs are illustrative only.

## Screenshots
_Placeholder: add dashboard screenshots here (disruptions, options, approval, audit badge)._ (No headless browser/Playwright installed in this environment; see BLOCKERS.md.)

## License
MIT (see `LICENSE`).
