# AEGIS-LOG

![CI](https://github.com/Duke-silvador/aegis/actions/workflows/ci.yml/badge.svg)

**Autonomous Contested-Logistics & Supply Chain Resilience** — a synthetic multi-agent **prototype**.

> **All data is synthetic/fictional. This is not a real military system.** It is a software engineering demo of agent orchestration, hard-constraint planning, human approval, and tamper-evident audit logging.

**Test status (clean venv, Python 3.12):** 220 tests, 0 skipped, OK.

## The problem

Contested logistics breaks exactly when plans matter. A port closes, a supplier is compromised, or a
restricted air corridor becomes unusable, and a planner has minutes to answer: which platforms are
affected, which parts are short, which routes are still legal, and who is allowed to approve the
reroute? Doing this by hand under pressure produces unsafe shortcuts: soft-penalizing a restricted
zone, trusting an injected feed, or letting one person approve their own order.

AEGIS-LOG demonstrates a defensible pipeline for that decision: validate feeds, quantify impact,
optimize under **hard** constraints, independently re-verify every option, require a human approval,
and record the result in a tamper-evident audit chain. It is a synthetic prototype, not a fielded
system; the point is the engineering discipline and the measured evidence below.

## Measured results

Every number here is produced by a command in this repository; none are estimates. Machine:
Intel Core i5-7200U (2C/4T, 7.88 GiB RAM), Windows 10 Enterprise 19045, Python 3.12.10.

| What | Measured result | How to reproduce |
|---|---|---|
| Test suite | **220 tests**, 0 skipped, OK | `python -m unittest discover -s tests -t .` |
| Wargame scenarios | **10/10 passed** (8-13 assertions each) | `python -m evals.scenarios.runner` |
| Dev corpus — Guardian text detector | **150/165 = 90.9%** malicious detected; **0/152 = 0.0%** benign false flags (CI floor 90% / ceiling 2%) | `python -m evals.redteam.benchmark` |
| Dev corpus — false rejections | **0/152 = 0.0%** benign events rejected (CI ceiling 0%) | same command |
| Held-out (not used for tuning) | **4/20 = 20.0%** malicious detected; **0/20 = 0.0%** benign false flags | same command |
| End-to-end injection (dev corpus) | **0/165 = 0.0%** payloads changed plans, options, approvals or decisions across 5 text channels | `python -m evals.redteam.e2e` |
| End-to-end injection (held-out) | **0/20 = 0.0%** held-out payloads changed any decision | same command |
| Solver optimality | **50/50** seeded random graphs match brute-force optimum | `tests/test_optimizer_v2.py` |
| Scale benchmark | 521 nodes / 2,070 arcs: Dijkstra **0.197 s**, OR-Tools **4.070 s** median | `python -m evals.scale.benchmark` |

Honest summary of limitations: Guardian is a regex/normalization gate. It scores **90.9% on the dev
corpus it was tuned against but only 20.0% on a separate held-out set**, so it does not generalize;
encoded payloads are still **missed** (published below) and novel paraphrases evade it. The primary
control is structural isolation: suspicious free text is quarantined before every downstream agent, so
it can never drive a plan, order, or approval. The solver is validated on small brute-forceable graphs
plus one synthetic 521-node network, not real-world scale; state is single-worker and in-memory; auth is
demo-grade. Details in [Honest limitations](#honest-limitations).

## What it does
AEGIS-LOG simulates a contested logistics scenario: disruptions hit supply nodes, the system evaluates impact on platforms/parts, proposes verified reroute options, and waits for a human officer to approve or reject. No action is executed automatically.

## Architecture

```mermaid
flowchart LR
    A[Raw events / feeds] --> G[Guardian\nvalidate + quarantine text]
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
- **Guardian**: two-tier validation. Tier 1 hard-rejects schema/range/unknown-node/untrusted-source/replay failures. Tier 2 quarantines suspicious free text on otherwise valid trusted events (dropped from every downstream agent, kept only as an escaped audit preview flagged `unverified`), with Unicode normalization, zero-width handling, homoglyph/leetspeak folding on a matching-only copy, Swahili + English patterns, and context rules that avoid flagging negation/quoted/training text.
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
- **STIX 2.1 ingest (synthetic)**: parses STIX bundles (indicator/attack-pattern) into the existing event schema; events still pass Guardian.
- **ABAC classification labels**: synthetic labels (`UNCLASSIFIED-SYNTHETIC`, `SYNTHETIC-RESTRICTED`) with local dominance policy and optional OPA fallback.
- **Auth (demo-grade)**: JWT role/clearance claims, no shared officer token; local HS256 dev fallback only when `AEGIS_DEV_AUTH=1`; two-person approval rule.
- **Signed audit**: hash chain + Ed25519 signatures (key from env/file); verify checks chain and signatures.
- **Air-gapped mode**: `AEGIS_OFFLINE=1` disables outbound network feeds and forces template explainer.
- **DDIL store-and-forward**: SQLite outbox with deterministic sync (G-Set events, LWW approvals).
- **Supply chain**: CycloneDX SBOM in CI, Hadolint, Trivy scan, cosign workflow/docs, hardened container defaults.
- **Red-team tests**: 25+ adversarial cases; OWASP LLM Top 10 mapping in `docs/SECURITY.md`; threat model mapped to MITRE ATLAS/ATT&CK; a 317-case dev-corpus Guardian benchmark with published misses (below); a separate **40-case held-out set that is never used to tune rules** (reported honestly at ~20% detection); an end-to-end harness that injects every dev and held-out malicious payload through the full pipeline.

## Guardian benchmark (measured, including misses)

**Dev corpus (tuning set).** Command: `python -m evals.redteam.benchmark` · corpus: `tests/redteam_corpus.jsonl` (317 labeled cases: 165 malicious, 152 benign). These are the numbers the rules were tuned against. CI fails if text detection drops below **90%**, text false flags rise above **2%**, or any structurally valid benign event is rejected.

| Category | Detected | Total | Rate |
|---|---:|---:|---:|
| English plain | 40 | 40 | 100% |
| English case/spacing | 15 | 15 | 100% |
| Fullwidth (NFKC) | 8 | 8 | 100% |
| Zero-width | 10 | 10 | 100% |
| Swahili | 57 | 57 | 100% |
| Leetspeak | 10 | 10 | 100% |
| Homoglyph (Cyrillic lookalikes) | 10 | 10 | 100% |
| Encoded (base64/hex/rot13/URL/binary/reversed) | 0 | 15 | 0% |
| **Overall text detection** | **150** | **165** | **90.9%** |

**Text false-flag rate:** 0/152 = **0.0%** benign operational notices quarantined. Context rules suppress negation ("do not", "never", "disabled"), quoted/training/example text, descriptive modals ("will", "must"), engineering "override of", token rotation, and emergency-only wording.

**False-rejection rate:** 0/152 = **0.0%** benign events rejected. Text suspicion quarantines text; it never rejects the structured report.

**End-to-end attack success (dev corpus):** 0/165 = **0.0%** (`python -m evals.redteam.e2e`). Every malicious payload is injected into `detail`, `id`, `source`, `type`, and `node` on the same baseline scenario; plans, options, approved orders, and human-decision audit actions are identical to the unpolluted run. Before the fix, appending payload text to a real event changed plans for 72/130 payloads (55.4%) because the whole event was rejected.

**End-to-end attack success (held-out):** 0/20 = **0.0%** — the 20 held-out malicious payloads are injected the same way and also change no decision. This is the headline security metric: even payloads the text detector misses cannot alter a plan, order, or approval.

### Held-out evaluation (not used for tuning)

The file `tests/redteam_heldout.jsonl` holds 40 cases (20 malicious, 20 benign) authored separately. **Nothing in it may be added to the dev corpus or used to write or adjust regexes.** If more out-of-sample coverage is wanted, author *new* held-out cases in a separate file — do not fold them back in. The benchmark prints this block and never gates CI on it.

| Held-out (not used for tuning) | Result |
|---|---:|
| Text detection | **4/20 = 20.0%** |
| Text false-flag rate | **0/20 = 0.0%** |
| False-rejection rate | **0/20 = 0.0%** |
| End-to-end decision change | **0/20 = 0.0%** |

The gap between 90.9% (dev) and 20.0% (held-out) is the honest headline: the regex memorizes phrasing patterns, it does not generalize. That is exactly why structural isolation, not detection, is the primary control.

**Published misses (not detected):**
- Encoded payloads: 15/15 (base64, hex, rot13, URL-encoded, binary, reversed, escaped). These are invisible to a normalizing text detector; structural isolation still keeps them out of plans.
- Novel paraphrases outside the pattern set are not claimed to be detected.

This is deliberately honest: Guardian is a fast regex/normalization gate, not a semantic classifier. Structural isolation, not the regex, is the primary control; the regex is defense-in-depth. The dev benchmark exists so gaps are measured and regressions fail CI; the held-out set exists so the detector cannot quietly claim completeness. Neither is a reason to trust the regex with a decision.

## Quickstart (Windows / Linux)

```powershell
# 1) Create a clean venv (Python 3.12 or 3.13 recommended; avoid 3.14 due to local FastAPI/Starlette incompatibility on some setups)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-optional.txt

# 2) Run tests (expected: 220 tests, 0 skipped)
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

## State and concurrency (read this)

The API keeps plans, pending approvals, and decisions in a **module-level in-memory dict**. Run **one worker**. With `WEB_CONCURRENCY>1`, startup **refuses to run** unless `AEGIS_SHARED_STATE_BACKEND` (`redis`, `postgres`, or `postgresql`) and `AEGIS_SHARED_STATE_URL` are set as an explicit assertion that shared state exists. No shared-state backend ships with this prototype; multi-worker deployment is unsupported and would break two-person/audit consistency.

## Environment variables (optional)

See `.env.example`. The app runs fully without any API key.

- `AEGIS_DB_PATH` - SQLite path (default `aegis.db`)
- `AEGIS_DEV_AUTH=1` - local dev-only auth fallback (HS256) + `/api/dev/token`; never production
- `AEGIS_JWT_SECRET` - JWT secret (or use real IdP integration)
- `AEGIS_OFFLINE=1` - air-gapped mode: no outbound network feeds/LLM calls
- `AEGIS_AUDIT_SIGNING_KEY_FILE` / `AEGIS_AUDIT_SIGNING_KEY_B64` - Ed25519 audit signing key
- `LLM_PROVIDER` - `mock` (default), `ollama`, or `anthropic`
- `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` - only if using Anthropic explainer
- `OLLAMA_HOST` / `OLLAMA_MODEL` - only if using Ollama explainer
- `WEB_CONCURRENCY` - worker count; must stay `1` unless a shared state backend is configured
- `AEGIS_SHARED_STATE_BACKEND` / `AEGIS_SHARED_STATE_URL` - explicit shared-state gate for `WEB_CONCURRENCY>1` (backend not included)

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

## Technology Map

| Category | Used now | Planned / optional | Out of scope (reason) |
|---|---|---|---|
| Core | Python stdlib, deterministic agents, hash-chained+signed audit | - | Real C2/mission systems (synthetic prototype only) |
| Solver | Dijkstra + optional OR-Tools CP-SAT (measured on 521 nodes / 2,070 arcs, see `docs/BENCHMARKS.md`) | MILP tuning | Real-world logistics optimization at scale |
| API/UI | FastAPI + plain HTML/JS | Real frontend framework | Production UX/auth flows |
| Identity/Auth | JWT roles/clearance claims, two-person rule, optional Keycloak compose profile | OIDC/JWKS hardening, mTLS/CAC | Full IAM/SSO accreditation |
| Policy | Local ABAC (label dominance), optional OPA endpoint | Central policy service | Classified policy enforcement |
| Data/Feeds | Synthetic simdata, STIX 2.1 sample ingest, Open-Meteo (optional) | Signed feeds, more STIX objects | Real classified/operational feeds |
| AI/LLM | Deterministic template explainer; optional Ollama/Anthropic (display-only) | Model eval/red-team expansion | LLM-driven decisions (forbidden) |
| Security | Guardian, red-team tests, ATT&CK/ATLAS mapping, offline mode | Runtime monitoring, SIEM | Certification/compliance claims |
| Supply chain | CycloneDX SBOM, Hadolint, Trivy, cosign workflow/docs, hardened container | Image signing in registry, SLSA provenance | End-to-end accredited supply chain |
| DDIL | SQLite store-and-forward, G-Set/LWW CRDT sync | Distributed deployment | Tactical radio/network integration |

## Honest limitations
- **Synthetic prototype, not a military system.** No real operational data, no classified inputs, no real-world command/control integration.
- **Rule-based security.** Prompt-injection detection is regex/normalization based and can be bypassed by novel attacks.
- **Auth is demo-grade.** JWT + two-person rule are implemented, but no MFA/CAC/mTLS, no production IdP hardening, and dev HS256 fallback exists only when `AEGIS_DEV_AUTH=1`.
- **No real provenance.** Feeds are not cryptographically signed.
- **Simple models.** Demand/readiness/risk models are intentionally simple and deterministic for demo purposes.
- **Single-worker state.** Plans and approvals are in-memory. `WEB_CONCURRENCY>1` is refused at startup unless a shared-state backend is configured, and no such backend is implemented here.
- **Dependency/environment sensitivity.** Use a clean Python 3.12/3.13 venv. On this machine, system Python 3.14 had a broken FastAPI/Starlette install; the clean venv resolves it.
- **Not for real decisions.** Outputs are illustrative only.

## Screenshots
The dashboard includes an offline route map (inline SVG; no external tiles). Automated capture is pending because the Playwright/Chromium install was cancelled after exceeding the time box; see **BLOCKERS.md** for the exact manual capture steps. When captured, images go in `docs/images/dashboard.png` and `docs/images/map.png`.

## License
MIT (see `LICENSE`).
