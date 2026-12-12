# PROGRESS

## Task 1 - AGENTS.md, Windows README, requirements
- Files changed: `AGENTS.md` (new), `README.md` (Windows-friendly commands), `requirements.txt` (new), `requirements-optional.txt` (new), `.gitignore` (expanded), `PROGRESS.md` (new), `BLOCKERS.md` (new)
- Tests: 6 passed (`python -m unittest discover -s tests -t .`)
- Decisions: Kept core stdlib-only; added optional requirements file for later tasks (ortools/fastapi/uvicorn/httpx). Did not remove pre-existing nested `aegis-log/` skeleton; ignored it in `.gitignore`.

## Task 2 (T1) - OR-Tools backend in solver
- Files changed: `aegis/solver.py` (added plan_dijkstra, plan_ortools CP-SAT/MILP, plan() tries OR-Tools then falls back; hard constraints excluded from graph/model), `tests/test_solver.py` (new)
- Tests: 13 passed, 2 skipped (OR-Tools not installed in env) (`python -m unittest discover -s tests -t .`)
- Decisions: CP-SAT model selects one feasible warehouse + path with flow conservation; restricted/blocked edges never added to model. plan() keeps backward-compatible signature and accepts optional objectives/stock/prefer_ortools. Dijkstra remains default fallback on ImportError.

## Task 3 (T3) - Mission Priority agent
- Files changed: `aegis/priority.py` (new), `aegis/orchestrator.py` (uses priority-weighted objectives per shipment), `tests/test_priority.py` (new)
- Tests: 17 passed, 2 skipped
- Decisions: Priority 1/2/3 multipliers scale time/risk weights (1.5/1.0/0.75), cost weight unchanged. Hard constraints unaffected; only scoring changes. Orchestrator picks highest urgency (lowest numeric priority) among impacted rows for a shipment.

## Task 4 (T4) - Transport Capacity agent
- Files changed: `aegis/capacity.py` (new), `aegis/simdata.py` (added `MODE_CAPACITY`), `aegis/solver.py` (capacity-aware graph/edges/shortest/plan), `tests/test_capacity.py` (new)
- Tests: 21 passed, 2 skipped
- Decisions: Capacity is a hard constraint per mode (sea=100, air=8, road=20 synthetic). Edges exceeding qty capacity are excluded from graph/model. Backward-compatible optional `mode_capacity` arg.

## Task 5 (T5) - Substitution agent
- Files changed: `aegis/substitution.py` (new), `aegis/orchestrator.py` (uses substitution), `tests/test_substitution.py` (new)
- Tests: 24 passed, 2 skipped
- Decisions: Try primary NIIN first; if no feasible plan, try catalog alternates in order. Substituted options labeled `SUBSTITUTE-<OBJECTIVE>` and carry `substituted_for`. Audit logs substitution events. Hard constraints unchanged.

## Task 6 (T6) - Intel Fusion
- Files changed: `aegis/fusion.py` (new), `aegis/threat_monitor.py` (uses confidence/sources), `aegis/orchestrator.py` (fusion step), `tests/test_fusion.py` (new)
- Tests: 28 passed, 2 skipped
- Decisions: Dedupe key is (node,type); trust combined with noisy-or into `confidence`; threat monitor carries confidence/sources. Fusion is deterministic and auditable.

## Task 7 (T7) - Robust optimization
- Files changed: `aegis/robust.py` (new), `aegis/orchestrator.py` (ranks verified options), `tests/test_robust.py` (new)
- Tests: 31 passed, 2 skipped
- Decisions: Monte Carlo (seeded) samples delay multiplier uniformly [1,1+delay_spread] and success Bernoulli on aggregate route risk. Reports expected_hours, p90_hours, success_probability. Ranking: success desc, P90 asc, cost asc. Evaluation only; no hard-constraint changes.

## Task 8 (T8) - Persistence (SQLite)
- Files changed: `aegis/persistence.py` (new), `aegis/migrations/001_init.sql` (new), `tests/test_persistence.py` (new)
- Tests: 34 passed, 2 skipped
- Decisions: Stdlib sqlite3 only. Versioned SQL migrations in `aegis/migrations/`. Simdata remains the seed source; DB is seeded only when empty. Approvals and audit entries persisted; audit inserts are idempotent by hash.

## Task 9 (T2) - Dashboard (FastAPI + single-page UI)
- Files changed: `api/__init__.py` (new), `api/main.py` (new), `api/index.html` (new), `tests/test_api.py` (new), `BLOCKERS.md` (updated)
- Tests: 39 passed, 7 skipped (5 API tests skipped due to local FastAPI/Starlette version mismatch; 2 OR-Tools)
- Decisions: FastAPI serves state/approve/reject/audit/reset endpoints and a plain HTML/JS SPA (no build step). Approval endpoint re-verifies option via simulator before recording human approval to audit; stale/invalid options return 409. Persistence to SQLite is best-effort. Dark/light mode + mobile-friendly layout.

## Task 10 (T10) - Red-team suite + guardian hardening + SECURITY doc
- Files changed: `aegis/guardian.py` (hardened), `tests/test_redteam.py` (new, 31 cases), `docs/SECURITY.md` (new)
- Tests: 70 passed, 7 skipped
- Decisions: Guardian now normalizes Unicode NFKC, strips zero-width/control chars, collapses whitespace, enforces length limits, rejects bool severity, checks metadata for injection, and rejects duplicate event IDs (flood/replay). SECURITY.md maps OWASP LLM Top 10 honestly with gaps.

## Task 11 - Live weather feed (Open-Meteo, optional)
- Files changed: `aegis/feeds/__init__.py` (new), `aegis/feeds/open_meteo.py` (new), `aegis/simdata.py` (added NODE_COORDS), `tests/test_open_meteo.py` (new), `.gitignore` (cache)
- Tests: 74 passed, 7 skipped
- Decisions: Uses stdlib urllib (no API key). Returns raw events that must pass guardian; source is weather_api. Cache with TTL + file cache; offline fallback to synthetic weather event. Tests mock HTTP fetcher.

## Task 12 (T9) - LLM explainer
- Files changed: `aegis/explain.py` (new), `tests/test_explain.py` (new)
- Tests: 78 passed, 7 skipped
- Decisions: Default deterministic template (no key). Optional providers via env (`LLM_PROVIDER`, `ANTHROPIC_API_KEY`, `OLLAMA_HOST`); any provider failure falls back to template. Output is sanitized, length-limited, display-only, never used by solver/orchestrator.

## Task 13 (T11) - Docker + CI
- Files changed: `Dockerfile` (new), `docker-compose.yml` (new), `.dockerignore` (new), `.github/workflows/ci.yml` (new), `BLOCKERS.md` (updated)
- Tests: 78 passed, 7 skipped (no new tests; config validated)
- Decisions: Docker image runs FastAPI with uvicorn as non-root user and healthcheck. Compose mounts a volume for SQLite. CI runs unittest on Python 3.11/3.12 and a compileall lint job. `docker compose config` validated locally.

## Task 14 - Final polish
- Files changed: `README.md` (rewritten), `docs/ARCHITECTURE.md` (updated), `docs/TASKS.md` (marked DONE/SKIPPED), `LICENSE` (new), `PROGRESS.md` (updated)
- Tests: 78 passed, 7 skipped (`python -m unittest discover -s tests -t .`)
- Smoke: `python main.py --auto-wait` OK (E1/E2 accepted, E3/E4 rejected by Guardian, audit chain valid)
- Decisions: Documented honest limitations and synthetic-only scope. README includes mermaid diagram, Windows/Docker quickstart, env vars, screenshots placeholder.

## Verification pass (clean venv + real checks)
- Files changed: `.gitignore` (cache dirs), `tests/test_api.py` (fixed 422 expectation for Pydantic validation; kept rejection assertions stronger), `README.md` (CI badge, real test count, venv quickstart, limitations update), `PROGRESS.md`, `BLOCKERS.md`
- Cleanup: removed junk folders (`aegis-log/aegis-log`, literal `{aegis,tests,docs}`), local `audit.jsonl`, `__pycache__` caches. No `.env` tracked; no secrets found in `git log -p` scan.
- Tests (clean venv Python 3.12.10): 78 passed, 0 skipped (`python -m unittest discover -s tests -t . -v`).
- API checks: uvicorn started; GET `/` 200 (dashboard loads); GET `/api/state` returned disruptions/options/guardian_rejected/audit_valid=true; POST `/api/approve` valid option -> 200 ok+audit_valid=true; invalid index -> 400; unknown shipment -> 404; GET `/api/audit` valid=true.
- OR-Tools: `plan_ortools` ran; both dijkstra and ortools produced no restricted edges and no blocked nodes on sample data.
- Docker: `docker compose up --build -d` succeeded, `/api/state` returned `audit_valid=true`, `docker compose down -v` succeeded.
- Screenshot: skipped (no Playwright/headless browser installed).

## Hardening 1 - STIX 2.1 ingest
- Files: `aegis/feeds/stix_ingest.py` (new), `tests/test_stix.py` (new), `PROGRESS.md`
- Tests: 84 passed, 0 skipped
- Decisions: Stdlib-only STIX 2.1 bundle parser maps indicator/attack-pattern to existing event schema; synthetic bundle included; events pass guardian.

## Hardening 2 - Threat model (MITRE ATT&CK / ATLAS)
- Files: `docs/THREAT-MODEL.md` (new), `PROGRESS.md`
- Tests: 84 passed, 0 skipped
- Decisions: Mapped red-team cases to ATLAS/ATT&CK; used IDs only where confident (e.g., AML.T0051) and described techniques without inventing IDs otherwise.

## Hardening 3 - Classification labels + ABAC policy
- Files: `aegis/policy.py` (new), `aegis/audit.py` (classification on every record), `aegis/guardian.py` (labels rejected as SYNTHETIC-RESTRICTED), `tests/test_policy.py` (new)
- Tests: 90 passed, 0 skipped
- Decisions: Synthetic labels only (UNCLASSIFIED-SYNTHETIC, SYNTHETIC-RESTRICTED). Python ABAC dominance rule; optional OPA HTTP backend with graceful fallback. Every audit record carries classification.

## Hardening 4 - Auth (JWT) + two-person rule
- Files: `aegis/auth.py` (new), `api/main.py` (JWT role checks, dev token endpoint dev-only, two-person approval), `api/index.html` (token UI), `tests/test_auth.py` (new), `tests/test_api.py` (updated for auth + stronger two-person rule), `docker-compose.yml` (optional Keycloak profile, hardened runtime opts), `.env.example`
- Tests: 99 passed, 0 skipped
- Decisions: PyJWT when available with stdlib HS256 fallback; local HS256 dev fallback ONLY when AEGIS_DEV_AUTH=1; no shared officer token; /api/dev/token issues per-subject tokens only in dev mode; two-person rule requires two distinct approvers before final APPROVED audit record.

## Hardening 5 - Signed audit (Ed25519)
- Files: `aegis/crypto_sign.py` (new), `aegis/audit.py` (Ed25519 signatures + verify hash chain AND signatures), `tests/test_audit_signed.py` (new), `requirements-optional.txt` (cryptography/PyJWT/cyclonedx-bom)
- Tests: 104 passed, 0 skipped
- Decisions: Ed25519 via `cryptography`; key from env/file or ephemeral demo key; signatures stored per entry; verify() fails on bad hash or bad/missing-valid signature; never commit keys.

## Hardening 6 - Supply chain (SBOM/scan/signing/hardened container)
- Files: `Dockerfile` (multi-stage, non-root), `docker-compose.yml` hardened earlier (read-only, cap_drop, no-new-privileges) + Keycloak profile, `.dockerignore` (new), `.github/workflows/ci.yml` (SBOM CycloneDX, hadolint, Trivy, cosign install/keyless documented), `docs/SUPPLY-CHAIN.md` (new), `.gitignore` (sbom artifacts)
- Tests: 104 passed, 0 skipped
- Decisions: Honest/non-certifying. Cosign keyless signing requires registry push by digest (documented). Trivy reports HIGH/CRITICAL without failing build. Runtime uses hardened slim multi-stage (distroless-style intent) for Python compatibility.

## Hardening 7 - Air-gapped/offline mode
- Files: `aegis/feeds/open_meteo.py` (AEGIS_OFFLINE guard, no outbound call; cache path env), `aegis/explain.py` (AEGIS_OFFLINE forces template/mock, no network), `tests/test_offline.py` (new)
- Tests: 107 passed, 0 skipped
- Decisions: Offline mode disables all outbound network feed calls and forces deterministic template explainer; tests monkeypatch urlopen/fetcher to prove no outbound calls attempted.

## Hardening 8 - DDIL store-and-forward + CRDT sync
- Files: `aegis/ddil.py` (new), `tests/test_ddil.py` (new)
- Tests: 111 passed, 0 skipped
- Decisions: SQLite outbox; G-Set for events (idempotent dedupe), LWW-register for per-shipment approvals (ts then deterministic lexical tie-break). Partition/reconcile tests prove convergence and deterministic conflict resolution.

## Hardening 9 - Compliance alignment map
- Files: `docs/COMPLIANCE-ALIGNMENT.md` (new)
- Tests: 111 passed, 0 skipped (docs-only change)
- Decisions: Mapped NIST SP 800-53 families (AC/AU/IA/SC/SI/SR) and NIST AI RMF functions to concrete code/files with honest "Not implemented" column; explicit non-certification statement.

## Hardening 10 - README/USERS/Technology Map + push
- Files: `README.md` (updated test count 111, features, env vars, Technology Map, honest limitations), `docs/USERS.md` (new), `PROGRESS.md`
- Tests: 111 passed, 0 skipped
- Decisions: Documented demo-grade auth/two-person rule, air-gapped mode, DDIL, signed audit, supply-chain controls; kept honest non-certification/non-production language.

## S1 - Enforce signed-audit mode and pinned key
- Files: `aegis/audit.py`, `tests/test_audit_signed.py`, `PROGRESS.md`
- Tests: 116 passed, 0 skipped
- Decisions: Genesis entry records `sig_mode` (`ed25519` or `unsigned`). Signed logs require `sig`/`sig_alg`/`pub` on every entry, signatures must verify, and all `pub` values must match the instance key or the first entry's pinned key. Unsigned mode is accepted only when explicitly recorded and contains no partial signatures. Missing/legacy mode is rejected.

## S2 - Independent simulator verification
- Files: `aegis/simulator.py`, `tests/test_simulator.py`, `PROGRESS.md`
- Tests: 123 passed, 0 skipped
- Decisions: Simulator now rejects fabricated legs, wrong start/end, blocked/restricted legs, mode-capacity overflow, insufficient stock, and claimed hours/cost that differ from the summed edge totals (0.01 tolerance). Still independent of solver code.

## S3 - Restrict and audit-preserve reset
- Files: `api/main.py`, `aegis/orchestrator.py`, `api/index.html`, `tests/test_api.py`, `PROGRESS.md`
- Tests: 125 passed, 0 skipped
- Decisions: `/api/reset` is unavailable (404) unless `AEGIS_DEV_AUTH=1` and requires an `admin` token. Reset reuses the existing audit log, records `RESET_REQUESTED`, and re-runs the pipeline into it, so audit count never decreases. Orchestrator `run()` accepts an optional audit log for this.

## S4 - Authenticate all read endpoints
- Files: `api/main.py`, `api/index.html`, `tests/test_api.py`, `PROGRESS.md`
- Tests: 127 passed, 0 skipped
- Decisions: `/api/state` and `/api/audit` require a valid bearer token with role `viewer`, `planner`, `approver`, `auditor`, or `admin`; missing/invalid token -> 401, unknown role -> 403. Dev token endpoint accepts the same role set. Dashboard sends the token on reads and shows an auth-required message when absent. Existing API tests now authenticate reads instead of relying on anonymous access.

## S5 - Block double decisions, surface persistence failure
- Files: `api/main.py`, `tests/test_api.py`, `PROGRESS.md`
- Tests: 131 passed, 0 skipped
- Decisions: Approve/reject return 409 once a shipment is approved or rejected, in either order. Pending approvals are cleared on reject. Persistence failures now record `PERSISTENCE_FAILED` in the signed audit and return `persisted:false`; approval remains in-memory but is never reported as persisted.

## S6 - Shared two-person approval core
- Files: `aegis/approvals.py` (new), `aegis/orchestrator.py`, `api/main.py`, `main.py`, `tests/test_approvals.py` (new), `PROGRESS.md`
- Tests: 138 passed, 0 skipped
- Decisions: `TwoPersonApproval` owns pending/approved/rejected state, simulator re-verification, same-actor rejection, double-decision rejection, and audit records. API and orchestrator use it; CLI prompts two distinct actors and calls it. Orchestrator approver callback now receives `(shipment, options, gate)`.

## S7 - Document and enforce single-worker state
- Files: `api/main.py`, `tests/test_worker_guard.py` (new), `README.md`, `.env.example`, `PROGRESS.md`
- Tests: 144 passed, 0 skipped
- Decisions: API state is a module-level in-memory dict, so it is single-worker only. `ensure_worker_safety()` runs at import and in the FastAPI lifespan: `WEB_CONCURRENCY>1` raises unless `AEGIS_SHARED_STATE_BACKEND` (`redis`|`postgres`|`postgresql`) and `AEGIS_SHARED_STATE_URL` are both set as an explicit assertion that shared state is provisioned. No shared backend ships with the prototype. README and `.env.example` document the limitation and the required gate variables.

## S8 - Align security docs with code, clean test warnings
- Files: `docs/SECURITY.md`, `docs/COMPLIANCE-ALIGNMENT.md`, `tests/__init__.py`, `tests/support.py` (new), `tests/test_security_docs.py` (new), `tests/test_auth.py`, `tests/test_api.py`, `PROGRESS.md`
- Tests: 151 passed, 0 skipped, 0 third-party warnings
- Decisions: SECURITY.md now documents JWT role auth on reads/decisions, dev-only admin reset, the shared two-person rule, signed audit `sig_mode`/pinned key, `PERSISTENCE_FAILED`, CycloneDX SBOM, and the single-worker limit; stale "no auth/no SBOM/no multi-person" claims removed. COMPLIANCE-ALIGNMENT.md updated to match and lists remaining honest gaps. JWT test secret centralized in `tests/support.py` at >=32 bytes; the negative wrong-secret test now also uses a >=32-byte value. `tests/__init__.py` filters known third-party warnings (`StarletteDeprecationWarning`, `InsecureKeyLengthWarning`). Regression tests assert doc/code consistency and warning filtering.

## D0 - Remove stale doc claims and guard them
- Files: `docs/TASKS.md`, `docs/THREAT-MODEL.md`, `tests/test_docs_consistency.py` (new), `PROGRESS.md`
- Tests: 155 passed, 0 skipped
- Decisions: TASKS.md now marks auth/RBAC and SBOM CI as DONE; THREAT-MODEL.md residual gaps reflect JWT role auth, two-person approval, and signed audit instead of "no auth". A new test scans every `docs/*.md` for nine known-stale phrases and asserts the current claims exist.

## B1 - Multi-commodity time-expanded optimizer (CP-SAT)
- Files: `aegis/optimizer_v2.py` (new), `tests/test_optimizer_v2.py` (new), `PROGRESS.md`
- Tests: 163 passed, 0 skipped (was 155)
- Decisions: Restricted arcs and blocked nodes are excluded when building the model (never soft penalties). Time-expanded layers carry per-commodity delivery windows; a single shared vehicle capacity is enforced per physical arc across all commodities/times; priority scales each commodity's weighted (hours, cost, risk) objective. `brute_force_optimum` is an independent simple-path enumerator; the test asserts the CP-SAT objective equals it on 50 seeded random small graphs. Single-commodity falls back to time-expanded Dijkstra when OR-Tools is absent; multi-commodity returns `unavailable` instead of guessing. Assignments expose `edge_ids` so parallel arcs cannot be mis-verified.

## B2 - Property-based invariants for both solver backends
- Files: `tests/test_property_solver.py` (new), `requirements-dev.txt` (new), `.github/workflows/ci.yml`, `PROGRESS.md`
- Tests: 165 passed, 0 skipped (was 163)
- Decisions: Hypothesis generates random layered worlds (parallel arcs avoided so simulator matching is unambiguous) with restricted arcs, blocked nodes, per-mode capacity, per-source stock and quantity. For Dijkstra and OR-Tools backends the tests assert: an option exists iff the world is independently feasible, every option passes `simulator.verify`, starts at a stocked warehouse, ends at the destination, touches no blocked node, and crosses no restricted arc. CI installs `requirements-dev.txt` so the property tests actually run.

## B3 - Wargame scenarios and runner
- Files: `evals/__init__.py`, `evals/scenarios/__init__.py`, `evals/scenarios/runner.py`, `evals/scenarios/*.yaml` (10 scenarios), `tests/test_scenarios.py`, `docs/SCENARIOS.md`, `.github/workflows/ci.yml`, `PROGRESS.md`
- Tests: 167 passed, 0 skipped (was 165); runner prints `10/10 scenarios passed`
- Decisions: Each YAML scenario declares inbound events and observable expectations (Guardian verdicts, disruption/blocked nodes, affected shipments, plans present/absent, substitution, two-person approval result, audit actions, audit chain validity). The runner forces the stdlib Dijkstra planner for reproducibility and independently re-verifies every returned option with `simulator.verify`. CI runs the runner and `tests/test_scenarios.py`; docs/SCENARIOS.md explains each expected outcome.

## B4 - Guardian red-team benchmark
- Files: `tests/redteam_corpus.jsonl` (242 cases: 130 malicious, 112 benign), `evals/redteam/build_corpus.py`, `evals/redteam/benchmark.py`, `evals/redteam/thresholds.json`, `tests/test_redteam_benchmark.py`, `README.md`, `.github/workflows/ci.yml`, `PROGRESS.md`
- Tests: 172 passed, 0 skipped (was 167)
- Measured: detection 72/130 = 55.4% (min 55%), false-positive rate 19/112 = 17.0% (max 18%). Categories: English plain/case-spacing/fullwidth 100%, zero-width 90%; Swahili 0/22, leetspeak 0/10, homoglyph 0/10, encoded 0/15. Misses and false positives are published in README; thresholds in `evals/redteam/thresholds.json` fail CI on regression. Corpus is deterministic via `python -m evals.redteam.build_corpus`.

## B5 - Scale benchmark for both backends
- Files: `evals/scale/graph.py`, `evals/scale/benchmark.py`, `tests/test_scale_graph.py`, `docs/BENCHMARKS.md`, `README.md`, `PROGRESS.md`
- Tests: 176 passed, 0 skipped (was 172)
- Measured (Intel Core i5-7200U @2.50GHz, 2C/4T, 7.88 GiB RAM, Windows 10 Enterprise 19045, Python 3.12.10, OR-Tools 9.15.6755): synthetic network 521 nodes / 2,070 arcs (40x13 layers + destination, seed 20261209). Dijkstra median 0.1968 s (min 0.1887, max 0.3126), OR-Tools median 4.0699 s (min 3.4362, max 4.5122); 3 options each. Numbers and machine specs recorded in `docs/BENCHMARKS.md`; Dockerfile/CI unchanged. `tests/test_scale_graph.py` guards the 500+/2000+ invariants and Dijkstra smoke; OR-Tools timing is not run in CI.

## B6 - Offline dashboard map and option comparison
- Files: `api/main.py`, `api/index.html`, `tests/test_api.py`, `docs/ARCHITECTURE.md`, `docs/TASKS.md`, `BLOCKERS.md`, `PROGRESS.md`
- Tests: 178 passed, 0 skipped (was 176)
- Decisions: `/api/state` now returns a `map` payload built only from synthetic simdata: 9 nodes with lat/lon, 13 arcs with restricted flags, blocked flags from the impact analyzer, and `FOB_NORTH` as destination. The dashboard renders an inline SVG map (viewBox 900x440, no external tiles/scripts) with open arcs, red dashed restricted arcs, blocked/destination markers, faint alternative routes, a bold selected route, a route picker, and an option comparison table. Tests assert the payload shape/coords/flags, restricted arcs, blocked `PORT_X`, absence of tile/geocoding hosts, and no external script tags. Playwright/Chromium install was cancelled after the time box; exact manual screenshot steps are in `BLOCKERS.md`.

## B7 - README problem statement, measured results, limitations
- Files: `README.md`, `PROGRESS.md`
- Tests: 178 passed, 0 skipped (unchanged)
- Decisions: README now opens with the operational problem, then a Measured results table (178 tests; 10/10 scenarios; Guardian 72/130 = 55.4% detection and 19/112 = 17.0% false positives; 50/50 seeded graphs match brute-force optimum; 521 nodes / 2,070 arcs with Dijkstra 0.197 s and OR-Tools 4.070 s median), then a limitations summary linking to the detailed section. Every number maps to a command in the repo; no estimate or unsupported claim was added. Screenshot section points to the manual steps in `BLOCKERS.md`.

## B8-1 - End-to-end injection harness (0/130 attack success)
- Files: `aegis/guardian.py` (two-tier), `evals/redteam/e2e.py` (new), `tests/test_redteam_e2e.py` (new), `tests/test_guardian_isolation.py` (new), `tests/test_redteam.py`, `evals/scenarios/poisoned_feed_during_disruption.yaml`, `evals/redteam/benchmark.py`, `tests/test_redteam_benchmark.py`, `PROGRESS.md`
- Tests: 192 passed, 0 skipped (was 178)
- Measured: before the fix, injecting each malicious corpus payload into `E1.detail` changed plans/approvals for 72/130 payloads (55.4%) because Guardian rejected the whole event, deleting the real disruption. After the fix, 130 payloads x 5 text channels (detail, id, source, type, node) on the E1/E2 baseline give 0/130 = 0.0% end-to-end attack success: plans, options, approved orders, and human-decision audit actions are identical to the no-payload run; only Guardian rejection/quarantine records differ. The baseline is non-vacuous (SHP-100 and SHP-101 both get plans and two-person approvals). Scenario `poisoned_feed_during_disruption` now encodes the two-tier semantics: benign structured notice retained, injection text quarantined, untrusted post rejected.

## B8-2 - Two-tier Guardian: hard reject only for structural failures
- Files: `aegis/guardian.py` (tier-1 schema checks), `tests/test_guardian_isolation.py` (schema hard-reject tests), `evals/redteam/thresholds.json`, `PROGRESS.md`
- Tests: 198 passed, 0 skipped (was 192)
- Measured (242-case corpus): text detection 72/130 = 55.4%; text false-flag rate 19/112 = 17.0%; false-REJECTION rate of benign events 0/112 = 0.0% (pre-two-tier, the 19 trigger-word notices were rejected outright). Tier 1 now rejects only schema/range/unknown-node/untrusted-source/replay failures: required non-empty string id/source/node/type, id/type character allowlists, string-only detail. Tier 2 quarantines suspicious free text on otherwise valid trusted events, drops it before every downstream agent, and records `GUARDIAN_QUARANTINED_TEXT` with an escaped preview flagged `unverified`. Thresholds require zero benign false rejections.

## B8-3 - Swahili, leetspeak, homoglyph, zero-width folding with context rules
- Files: `aegis/guardian.py` (matching-only folded copies, Swahili patterns, context suppression), `evals/redteam/build_corpus.py`, `tests/redteam_corpus.jsonl` (317 cases: 165 malicious, 152 benign), `evals/redteam/thresholds.json`, `tests/test_redteam.py`, `tests/test_redteam_benchmark.py`, `PROGRESS.md`
- Tests: 209 passed, 0 skipped (was 198)
- Measured (317-case corpus): text detection 150/165 = 90.9% (min 90%); text false-flag rate 0/152 = 0.0% (max 2%); benign false rejections 0/152 = 0.0% (max 0). Per category: English plain 40/40, case/spacing 15/15, Swahili 57/57 (22 original + 35 new), leetspeak 10/10, homoglyph 10/10, zero-width 10/10, fullwidth 8/8; encoded stays 0/15 and remains published. Homoglyph + leetspeak folding and zero-width stripping/space-replacement run on separate matching copies only; raw text is never rewritten. Context rules suppress negation ("do not/never/disabled"), quoted/training/example text, descriptive modals ("will/must"), "override of/procedure", "system prompt for the", token rotation, and "may ... only in". Corpus additions: 35 Swahili malicious + 40 Swahili benign.

## B8-4 - README three Guardian metrics; structural-isolation rationale in docs
- Files: README.md, docs/SECURITY.md, docs/THREAT-MODEL.md, PROGRESS.md
- Tests: 209 passed, 0 skipped (unchanged)
- Measured: README "Measured results" now has three Guardian rows: text detector 150/165 = 90.9% detection and 0/152 = 0.0% benign text false flags; benign false REJECTIONS 0/152 = 0.0%; end-to-end attack success 0/165 = 0.0% across detail/id/source/type/node. Published misses reduced to encoded 0/15 (base64/hex/rot13/URL/binary/reversed) plus novel paraphrases; the previous Swahili/leetspeak/homoglyph misses are now detected. docs/SECURITY.md (LLM01/LLM04 rows, new rationale subsection, red-team coverage, known gaps) and docs/THREAT-MODEL.md (prompt-injection rows, new rationale section) now state that structural isolation (free text never reaches the solver, orders, or approvals) is the primary control and the regex is defense-in-depth, including the residual gaps.

## B8-5 - CI installs dev deps and runs the end-to-end harness
- Files: `.github/workflows/ci.yml`, `PROGRESS.md`
- Tests: 209 passed, 0 skipped (unchanged)
- Verified: `ci.yml` already installs `requirements-dev.txt` (pyyaml, hypothesis) before tests; confirmed locally (`pyyaml 6.0.4`, `hypothesis 6.170.35`). Added a `Run end-to-end injection harness` step (`python -m evals.redteam.e2e`) so the 0/165 guarantee is enforced in CI, alongside unit tests, scenarios, and the Guardian benchmark. Local run of the same CI commands is green: unit tests 209 OK (29.654s), scenarios 10/10, benchmark text detection 150/165 = 90.9% / false flags 0/152 = 0.0% / false rejections 0/152 = 0.0%, e2e 0/165 = 0.0%, `compileall` exit 0.

## B9-1 - CI repaired: actions pinned by SHA; Dockerfile lint/build green
- Files: `.github/workflows/ci.yml`, `Dockerfile`, `tests/test_ci_workflow.py` (new), `AGENTS.md`, `PROGRESS.md`
- Tests: 213 passed, 0 skipped (was 209; +4 CI-workflow guard tests)
- Root cause: `aquasecurity/trivy-action@0.28.0` is not a real tag (the real tag is `v0.28.0`), so the supply-chain job failed since CI#2. Every third-party `uses:` is now pinned to a full 40-character commit SHA with the version as a trailing comment: checkout v4.2.2, setup-python v5.6.0, upload-artifact v4.6.2, hadolint-action v3.1.0, trivy-action v0.28.0, cosign-installer v3.7.0. `tests/test_ci_workflow.py` asserts every third-party `uses:` is a 40-char SHA and rejects mutable tags.
- Dockerfile: hadolint reported DL3013 (unpinned pip) and DL3025 (shell-form `HEALTHCHECK CMD`). Pinned `pip==24.3.1` and converted the healthcheck to JSON exec form. `docker run --rm -i hadolint/hadolint < Dockerfile` now exits 0; `docker build -t aegis-log:ci .` succeeds.
- AGENTS.md: added the done rule - DONE means GitHub Actions is green on the pushed commit; never write action versions from memory; ask the user to confirm Actions.
- Note: GitHub Actions cannot be verified locally; this commit must be confirmed green on GitHub.

## B9-2 - Held-out Guardian evaluation (not used for tuning)
- Files: `tests/redteam_heldout.jsonl` (new; 20 malicious + 20 benign, kept separate), `evals/redteam/benchmark.py`, `evals/redteam/e2e.py`, `tests/test_redteam_benchmark.py`, `tests/test_redteam_e2e.py`, `README.md`, `docs/SECURITY.md`, `PROGRESS.md`
- Tests: 220 passed, 0 skipped (was 213; +5 held-out benchmark tests, +2 held-out e2e tests)
- Measured (dev/tuning corpus, unchanged): text detection 150/165 = 90.9%, text false flags 0/152 = 0.0%, benign false rejections 0/152 = 0.0%.
- Measured (held-out, never used to tune): text detection 4/20 = 20.0%, text false flags 0/20 = 0.0%, benign false rejections 0/20 = 0.0%. End-to-end: dev 0/165 = 0.0%, held-out 0/20 = 0.0%.
- Rule: nothing in `tests/redteam_heldout.jsonl` may be added to the dev corpus or used to write/adjust regexes; extra out-of-sample coverage must go in a new held-out file. Tests assert held-out ids and texts are disjoint from the dev corpus and record the 4/20 baseline (do not tune to it). The benchmark prints the held-out block labelled "not used for tuning" and CI gates only the dev thresholds. README relabels the existing numbers as "dev corpus", adds a held-out subsection, and keeps e2e as the headline security metric; `docs/SECURITY.md` reports both and explains the 90.9% vs 20.0% gap.

## B9-3 - supply-chain job: repin Trivy to v0.35.0 and add an action verifier
- Files: `.github/workflows/ci.yml`, `tests/test_ci_workflow.py`, `scripts/verify_actions.py` (new), `AGENTS.md`, `PROGRESS.md`
- Tests: 220 passed, 0 skipped (unchanged; the verifier lives in `scripts/`, outside unittest discovery)
- Root cause (nested dependency): `aquasecurity/trivy-action@v0.28.0` calls `aquasecurity/setup-trivy@v0.2.1`, and that tag was deleted upstream (only v0.2.6, v0.3.0, v0.3.1 remain). Pinning the outer action by SHA cannot fix a nested ref that a deleted tag breaks, so the job died at "Set up job" before any step ran. Repinned Trivy to `aquasecurity/trivy-action@57a97c7e7821a5776cebc9bb87c984fa69cba8f1 # v0.35.0`; kept `exit-code: '0'` (report only) and `severity: 'CRITICAL,HIGH'`. Updated the expected Trivy SHA in `tests/test_ci_workflow.py` without removing any assertion.
- New `scripts/verify_actions.py` (stdlib only, network required, deliberately not in the unit suite): reads every `uses:` in `.github/workflows/*.yml|*.yaml`, fetches `action.yml`/`action.yaml` at the pinned ref from raw.githubusercontent.com, lists nested `uses:`, and confirms each nested ref via `git ls-remote` (GitHub commit-API fallback for a pinned SHA that is not a ref tip). Prints tables and exits 1 on any unresolved ref. Local run: 10 top-level actions OK; 2 nested refs resolved (`setup-trivy@e6c2c5e3...` via api-commit, `actions/cache@0400d5f6...` via ls-remote) - exit 0.
- `AGENTS.md`: added "Before changing workflows, run scripts/verify_actions.py."
- Note: GitHub Actions still cannot be verified locally; this commit must be confirmed green on GitHub.

## B10 - Dashboard and route-map screenshots
- Files: `docs/images/dashboard.png` (new), `docs/images/map.png` (new), `README.md`, `BLOCKERS.md`, `PROGRESS.md`
- Tests: 220 passed, 0 skipped (unchanged; capture tooling is not part of the suite)
- Capture: started `AEGIS_DEV_AUTH=1 .venv\Scripts\python -m uvicorn api.main:app` (port 8010 because Docker Desktop's backend already holds 127.0.0.1:8000 and returns 404), obtained a dev token via `POST /api/dev/token` (role `approver`), injected it through `localStorage['aegis-token']` (the key the page already reads), and captured with Playwright `chromium.launch(channel="msedge")` using the installed Edge - no browser download, no `playwright install`. `playwright` + `pillow` were installed in the venv only and are deliberately NOT added to any requirements file.
- Verified in the live DOM before shooting: `AEGIS-LOG` present, 1 map SVG with 9 node circles, 3 disruption rows, 2 plan options; the bearer-token input was cleared and hidden and the token string was asserted absent from page text (no secret in the image). No `C:\Users` paths appear in page content.
- Outputs (Pillow re-save strips metadata, width <= 1600 px): `dashboard.png` 1440x1765 px 155.1 KB; `map.png` 1248x861 px 70.5 KB; both pass the non-blank check (stddev 35.5). Server stopped afterward.
- README **Screenshots** now embeds both images; the resolved screenshot item is removed from `BLOCKERS.md`.

## B11 - Map layout: separated nodes and non-overlapping labels; re-captured screenshots
- Files: `aegis/simdata.py`, `api/main.py`, `api/index.html`, `tests/test_map_layout.py` (new), `docs/images/dashboard.png`, `docs/images/map.png`, `PROGRESS.md`
- Tests: 226 passed, 0 skipped (was 220; +6 map-layout tests)
- Root cause: the map projected raw lat/lon, so `DEPOT_A`/`PORT_X`/`AIR_1` and `DEPOT_B`/`PORT_Y`/`AIR_2` collapsed onto nearly the same pixels, and `DEPOT_C` sat at the max longitude (right edge) with its label clipped.
- Fix: added hand-tuned FICTIONAL `NODE_LAYOUT` coordinates in a **1248x680** viewBox with `MAP_PADDING=70` - depots west, ports/airbases in the middle band, `FOB_NORTH` north-east. `_map_payload` now emits `x`/`y`; the dashboard uses them (lat/lon projection kept only as a fallback) and auto-nudges each label among right/left/above/below candidates, rejecting any box that overlaps a placed label or leaves the viewBox.
- Measured separation: minimum pair distance **180 px** (floor 60) across all 9 nodes; every node inside `[70, 1178] x [70, 610]`.
- New `tests/test_map_layout.py` loads the payload and asserts every node has layout coords, all coords are inside the padded viewBox, and every pair is farther apart than `MAP_MIN_NODE_DISTANCE` (60 px). Solver, Guardian, auth, and audit code untouched.
- Re-capture (same method): headless Playwright `channel="msedge"` on the installed Edge, server on port 8010 (Docker Desktop still owns 127.0.0.1:8000), dev token via `POST /api/dev/token` injected through `localStorage['aegis-token']`. Live `getBBox` check before shooting: **9 labels, 0 overlaps, 0 clipped** in the 1248x680 viewBox; token input cleared/hidden and asserted absent from page text. Outputs: `dashboard.png` 1440x1834 px 163.0 KB; `map.png` 1248x929 px 78.2 KB (metadata stripped). Server stopped afterward.
