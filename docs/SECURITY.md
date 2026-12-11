# SECURITY (Synthetic Prototype)

This document maps AEGIS-LOG defenses to the **OWASP LLM Top 10 (2025-style categories)** honestly.
Scope: **synthetic demo prototype**, not a production military system. Where a control is partial,
the limitation is stated; nothing here is a certification claim.

## Authentication and authorization

- **JWT (HS256) validation** lives in `aegis/auth.py`. `AEGIS_JWT_SECRET` configures the shared secret;
  the local dev fallback secret is used **only** when `AEGIS_DEV_AUTH=1`.
- **Read endpoints** `/api/state` and `/api/audit` require a valid bearer token with role
  `viewer`, `planner`, `approver`, `auditor`, or `admin`.
- **Decision endpoints** `/api/approve` and `/api/reject` require role `approver` or `admin`.
- **Fail closed:** missing or invalid token -> `401`; valid token with a disallowed/unknown role -> `403`.
- **Dev token issuance** (`/api/dev/token`) is unavailable unless `AEGIS_DEV_AUTH=1`.
- **Reset** (`/api/reset`) is unavailable (`404`) unless `AEGIS_DEV_AUTH=1` **and** the caller is `admin`.
  Reset reuses the existing audit log and records `RESET_REQUESTED`, so audit count never decreases.
- The dashboard sends the bearer token on reads and approvals, and shows an auth-required message when absent.

## Human approval and excessive agency

- **Two-person rule** is implemented once in `aegis/approvals.py` and shared by the API, CLI, and
  orchestrator. The first distinct approver creates `APPROVAL_PENDING`; a second distinct approver
  records `APPROVED`. The same actor cannot supply both approvals.
- Every approve path **independently re-verifies** the option with `aegis/simulator.py` before any
  approval step is recorded. A failed re-verification records `APPROVAL_BLOCKED` and returns `409`.
- Approve/reject on an already-decided shipment returns `409`, in either order.
- If persistence fails after an in-memory approval, the API records `PERSISTENCE_FAILED` in the audit
  and returns `persisted:false`; the failure is never reported as a persisted approval.

## Audit integrity

- `aegis/audit.py` keeps a hash chain with optional **Ed25519** signatures.
- The genesis entry records `sig_mode` as `ed25519` or `unsigned`; unsigned mode is an explicit
  recorded setting, never a silent fallback.
- In signed mode, every entry must carry `sig`, `sig_alg`, and `pub`; all public keys must match the
  instance key or the first entry's pinned key. Missing/swapped signatures fail `verify()`.
- Unsigned mode rejects partial signatures and legacy chains with no recorded mode.
- `PERSISTENCE_FAILED`, reset, approvals, rejections, and blocked approvals all flow through the same
  tamper-evident log.

## State and concurrency

- API plans, pending approvals, and decisions live in a **module-level in-memory dict**, so the API is
  **single-worker only**. `WEB_CONCURRENCY>1` is refused at startup unless
  `AEGIS_SHARED_STATE_BACKEND` and `AEGIS_SHARED_STATE_URL` are set as an explicit assertion that
  shared state is provisioned. No shared-state backend ships with this prototype.

## OWASP LLM Top 10 mapping

| OWASP LLM Top 10 risk | Status | What AEGIS-LOG does | Limits / not covered |
|---|---|---|---|
| LLM01 Prompt Injection | Mitigated by design for free text; detector is defense-in-depth | **Two-tier Guardian.** Tier 1 hard-rejects schema/range/unknown-node/untrusted-source/replay failures. Tier 2 quarantines suspicious free text on an otherwise valid trusted event: the raw text is dropped before every downstream agent and kept only as an escaped audit preview flagged `unverified`; structured fields remain. Matching uses separate folded copies (NFKC, zero-width stripped and space-replaced, homoglyph and leetspeak folding) plus English and Swahili patterns with negation/quoted/training context rules. Measured on the **dev/tuning corpus**: text detection 150/165 = 90.9%, benign text false flags 0/152 = 0.0%, benign false rejections 0/152 = 0.0%. On a separate **40-case held-out set never used for tuning**: detection 4/20 = 20.0%, false flags 0/20 = 0.0%, false rejections 0/20 = 0.0%. End-to-end plan/approval change: 0/165 (dev) and 0/20 (held-out) = 0.0%. | Regex is bypassable and does **not generalize**: 90.9% on the tuned dev corpus vs 20.0% on held-out. Encoded payloads (0/15) and novel paraphrases evade it, so the primary control is **structural isolation** — free text never feeds the solver, orders, or approvals. A compromised trusted source that fabricates *structured* fields is out of scope for text rules; provenance signing and multi-source fusion are the only mitigations. |
| LLM02 Sensitive Information Disclosure | Partial | No secrets in code; `.env` gitignored; `.env.example` provided. LLM explainer uses env vars and mock fallback. | No runtime secret scanning, DLP, KMS integration, or redaction pipeline. Logs may contain synthetic operational details. |
| LLM03 Supply Chain | Partial | Core is stdlib-only; optional deps are isolated in `requirements-optional.txt`. CI generates a **CycloneDX** SBOM and runs Hadolint/Trivy; `docs/SUPPLY-CHAIN.md` documents the flow. | No dependency lockfile/pin enforcement, no signed provenance/SLSA claim, no cosign verification gate. |
| LLM04 Data and Model Poisoning | Partial | Guardian rejects untrusted sources, unknown nodes, out-of-range/tampered severity, duplicate flood/replay IDs, and schema-invalid fields. Fusion dedupes per node/type and computes confidence; every option is re-verified before approval. | No provenance cryptography, no signed feeds, no anomaly model. Trust list is static/synthetic. A compromised trusted source can fabricate structured fields; text rules cannot detect that. |
| LLM05 Improper Output Handling | Partial | LLM explainer output is display-only, sanitized to plain text, length-limited, and never fed to solver/orchestrator. | No structured output schema enforcement for real LLM providers; no HTML sanitizer beyond plain-text rendering. |
| LLM06 Excessive Agency | Strong for this scope | LLMs never select routes or change orders. Solver is deterministic code. Human approval is the only path that records `APPROVED`; the two-person rule is enforced in the shared approval core; the simulator re-verifies before approval. | JWT roles are endpoint-level only (no object/attribute-level authorization). Identity is dev-local; no enterprise IdP/SSO/MFA. |
| LLM07 System Prompt Leakage | Partial | Explainer uses a fixed local template by default; no hidden system prompt is exposed. Injection patterns include "system prompt" / "reveal secret". | If a real LLM provider is enabled later, provider-side prompt leakage risks remain. |
| LLM08 Vector and Embedding Weaknesses | N/A | No vector DB / embeddings / RAG in current prototype. | Future RAG must add retrieval validation and access controls. |
| LLM09 Misinformation | Partial | Solver/simulator produce deterministic evidence; explainer is labeled display-only. Robust Monte Carlo reports uncertainty (expected/P90/success probability). | LLM explanations may be wrong/misleading when real provider is enabled; no factuality evaluator in CI. |
| LLM10 Unbounded Consumption | Partial | Guardian enforces max field/detail lengths. Duplicate IDs rejected. OR-Tools solver has time limit. | No API rate limiting, no request quotas, no token/cost budget enforcement, no WAF. |

### Why structural isolation is the primary prompt-injection control

Decision inputs are validated structured fields; free text is never read by the solver, orchestrator,
or approval core. Guardian's regex only decides whether text is quarantined (and shown as an escaped
`unverified` audit preview). Therefore the system remains safe when detection fails: the published
encoded misses (0/15) cannot alter a plan, option, order, or approval because their text is never a
decision input. The regex is defense-in-depth — it keeps untrusted text away from agents/displays and
records the attempt in the audit log. Detection metrics are reported separately from false rejections
and end-to-end attack success so these claims stay falsifiable. A separate 40-case **held-out** set
(`tests/redteam_heldout.jsonl`, never used to tune rules) shows the detector generalizes poorly
(20.0% detection), which is precisely why its failures cannot be load-bearing: the held-out malicious
payloads still change **0/20** end-to-end decisions because their text never reaches a decision input.

## Red-team coverage

`tests/test_redteam.py` includes 30+ cases: prompt-injection variants (spaced, zero-width, Unicode
NFKC, leetspeak, homoglyph, Swahili, auto-approve, bypass, exfiltration, reveal secret/system prompt),
context-suppression counterexamples (negated policy, quoted training text), tampered severity/node,
spoofed source, schema-invalid fields (bad id/type, non-string detail), oversized fields/detail,
non-dict events, duplicate flood/replay, restricted-zone routing attempts, blocked-node routing,
stale/invalid option verification, insufficient-stock option, and audit tamper/reorder detection.

`tests/test_guardian_isolation.py` pins the two-tier contract: text is quarantined (not rejected) on a
valid trusted event, never reaches downstream agents, appears only as an escaped `unverified` audit
preview, and replay/schema/range/source failures still hard-reject. `tests/test_redteam_e2e.py` and
`evals/redteam/e2e.py` inject every malicious corpus payload into `detail`, `id`, `source`, `type`,
and `node` through the full pipeline: 0/165 = 0.0% (dev) change any plan, option, approved order, or
human-decision audit action, and the 20 held-out payloads are 0/20 = 0.0%.
`evals/redteam/benchmark.py` measures dev-corpus text detection (150/165 = 90.9%), text false flags
(0/152 = 0.0%), and benign false rejections (0/152 = 0.0%), and separately reports the held-out set.

**Held-out set (never used for tuning).** `tests/redteam_heldout.jsonl` contains 40 cases (20
malicious, 20 benign) authored independently of the dev corpus. Its rule is strict: nothing in it may be
added to the dev corpus or used to write or adjust regexes; additional out-of-sample coverage must go
in a new held-out file. The benchmark reports it separately and does not gate CI on it. Current honest
result: 4/20 = 20.0% detection, 0/20 false flags, 0/20 false rejections, 0/20 end-to-end decision change.
The 90.9% vs 20.0% gap is published deliberately so the regex is never mistaken for a complete control.

Additional suites cover signed-audit mode/key pinning (`tests/test_audit_signed.py`), independent
simulator verification (`tests/test_simulator.py`), API auth/role matrix, reset gating, double
decisions, and persistence failure (`tests/test_api.py`), the shared two-person core across CLI/API
(`tests/test_approvals.py`), and the single-worker guard (`tests/test_worker_guard.py`).

## Known gaps (honest)

- No enterprise IdP/SSO, MFA, or credential lifecycle; JWT roles are endpoint-level (no object-level authz).
- No production secret manager, KMS/HSM, or audit key rotation.
- No real feed signing/provenance.
- No rate limiting, WAF, or TLS termination config in this repository.
- No centralized immutable log service, secure timestamping, retention policy, or SIEM integration.
- Rule-based injection detection is bypassable by novel attacks and encoded payloads (15 published misses). It also does not generalize: 90.9% on the tuned dev corpus vs 20.0% on the held-out set. It is **defense-in-depth**: structural isolation (quarantined free text never reaches the solver, orders, or approvals) is the primary control.
- A compromised trusted feed can fabricate structured fields; text rules cannot detect that. No feed signing/provenance is implemented, so multi-source fusion and human approval are the only mitigations.
- SQLite persistence is local/demo-grade and the API state is in-memory and **single-worker**; no shared-state backend is implemented.
- No dependency lockfile enforcement or signed build provenance.
- Not evaluated for real operational use, and not certified/accredited against any standard.
