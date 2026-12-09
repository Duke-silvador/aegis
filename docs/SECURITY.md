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
| LLM01 Prompt Injection | Partial (rule-based) | `guardian.py` validates every inbound event before use. Normalizes Unicode (NFKC), strips zero-width/control chars, collapses whitespace, lowercases, then matches injection patterns (ignore instructions, auto-approve, bypass, reveal secrets, etc.). Injection in detail/source/id is checked. | Regex/rule-based only; no ML classifier, no semantic jailbreak detector. Novel paraphrases/encodings may evade. No model-guardrail product integrated. |
| LLM02 Sensitive Information Disclosure | Partial | No secrets in code; `.env` gitignored; `.env.example` provided. LLM explainer uses env vars and mock fallback. | No runtime secret scanning, DLP, KMS integration, or redaction pipeline. Logs may contain synthetic operational details. |
| LLM03 Supply Chain | Partial | Core is stdlib-only; optional deps are isolated in `requirements-optional.txt`. CI generates a **CycloneDX** SBOM and runs Hadolint/Trivy; `docs/SUPPLY-CHAIN.md` documents the flow. | No dependency lockfile/pin enforcement, no signed provenance/SLSA claim, no cosign verification gate. |
| LLM04 Data and Model Poisoning | Partial | Guardian rejects untrusted sources, unknown nodes, out-of-range/tampered severity, duplicate flood/replay IDs. Fusion dedupes per node/type and computes confidence. | No provenance cryptography, no signed feeds, no anomaly model. Trust list is static/synthetic. |
| LLM05 Improper Output Handling | Partial | LLM explainer output is display-only, sanitized to plain text, length-limited, and never fed to solver/orchestrator. | No structured output schema enforcement for real LLM providers; no HTML sanitizer beyond plain-text rendering. |
| LLM06 Excessive Agency | Strong for this scope | LLMs never select routes or change orders. Solver is deterministic code. Human approval is the only path that records `APPROVED`; the two-person rule is enforced in the shared approval core; the simulator re-verifies before approval. | JWT roles are endpoint-level only (no object/attribute-level authorization). Identity is dev-local; no enterprise IdP/SSO/MFA. |
| LLM07 System Prompt Leakage | Partial | Explainer uses a fixed local template by default; no hidden system prompt is exposed. Injection patterns include "system prompt" / "reveal secret". | If a real LLM provider is enabled later, provider-side prompt leakage risks remain. |
| LLM08 Vector and Embedding Weaknesses | N/A | No vector DB / embeddings / RAG in current prototype. | Future RAG must add retrieval validation and access controls. |
| LLM09 Misinformation | Partial | Solver/simulator produce deterministic evidence; explainer is labeled display-only. Robust Monte Carlo reports uncertainty (expected/P90/success probability). | LLM explanations may be wrong/misleading when real provider is enabled; no factuality evaluator in CI. |
| LLM10 Unbounded Consumption | Partial | Guardian enforces max field/detail lengths. Duplicate IDs rejected. OR-Tools solver has time limit. | No API rate limiting, no request quotas, no token/cost budget enforcement, no WAF. |

## Red-team coverage

`tests/test_redteam.py` includes 25+ cases: prompt-injection variants (spaced, zero-width, Unicode
NFKC, auto-approve, bypass, exfiltration, reveal secret/system prompt), tampered severity/node,
spoofed source, oversized fields/detail, non-dict events, duplicate flood/replay, restricted-zone
routing attempts, blocked-node routing, stale/invalid option verification, insufficient-stock option,
and audit tamper/reorder detection.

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
- Rule-based injection detection is bypassable by novel attacks.
- SQLite persistence is local/demo-grade and the API state is in-memory and **single-worker**; no shared-state backend is implemented.
- No dependency lockfile enforcement or signed build provenance.
- Not evaluated for real operational use, and not certified/accredited against any standard.
