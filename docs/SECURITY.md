# SECURITY (Synthetic Prototype)

This document maps AEGIS-LOG defenses to the **OWASP LLM Top 10 (2025-style categories)** honestly.
Scope: **synthetic demo prototype**, not a production military system.

## Defenses implemented

| OWASP LLM Top 10 risk | Status | What AEGIS-LOG does | Limits / not covered |
|---|---|---|---|
| LLM01 Prompt Injection | Partial (rule-based) | `guardian.py` validates every inbound event before use. Normalizes Unicode (NFKC), strips zero-width/control chars, collapses whitespace, lowercases, then matches injection patterns (ignore instructions, auto-approve, bypass, reveal secrets, etc.). Injection in detail/source/id is checked. | Regex/rule-based only; no ML classifier, no semantic jailbreak detector. Novel paraphrases/encodings may evade. No model-guardrail product integrated. |
| LLM02 Sensitive Information Disclosure | Partial | No secrets in code; `.env` gitignored; `.env.example` provided. LLM explainer uses env vars and mock fallback. | No runtime secret scanning, DLP, KMS integration, or redaction pipeline. Logs may contain synthetic operational details. |
| LLM03 Supply Chain | Partial | Core is stdlib-only. Optional deps listed in `requirements-optional.txt`. Docker/CI provided. | No SBOM generation, no dependency pin lockfile, no signature verification, no SCA gate in CI. |
| LLM04 Data and Model Poisoning | Partial | Guardian rejects untrusted sources, unknown nodes, out-of-range/tampered severity, duplicate flood/replay IDs. Fusion dedupes per node/type and computes confidence. | No provenance cryptography, no signed feeds, no anomaly model. Trust list is static/synthetic. |
| LLM05 Improper Output Handling | Partial | LLM explainer output is display-only, sanitized to plain text, length-limited, and never fed to solver/orchestrator. | No structured output schema enforcement for real LLM providers; no HTML sanitizer beyond plain-text rendering. |
| LLM06 Excessive Agency | Strong for this scope | LLMs never select routes or change orders. Solver is deterministic code. Human approval is the only path that records `APPROVED` in audit. API re-verifies option via simulator before approval. | No authn/authz/RBAC on API (demo). No multi-person approval workflow. |
| LLM07 System Prompt Leakage | Partial | Explainer uses a fixed local template by default; no hidden system prompt is exposed. Injection patterns include "system prompt" / "reveal secret". | If a real LLM provider is enabled later, provider-side prompt leakage risks remain. |
| LLM08 Vector and Embedding Weaknesses | N/A | No vector DB / embeddings / RAG in current prototype. | Future RAG must add retrieval validation and access controls. |
| LLM09 Misinformation | Partial | Solver/simulator produce deterministic evidence; explainer is labeled display-only. Robust Monte Carlo reports uncertainty (expected/P90/success probability). | LLM explanations may be wrong/misleading when real provider is enabled; no factuality evaluator in CI. |
| LLM10 Unbounded Consumption | Partial | Guardian enforces max field/detail lengths. Duplicate IDs rejected. OR-Tools solver has time limit. | No API rate limiting, no request quotas, no token/cost budget enforcement, no WAF. |

## Red-team coverage (tests/test_redteam.py)
Includes 25+ cases: prompt-injection variants (spaced, zero-width, Unicode NFKC, auto-approve, bypass, exfiltration, reveal secret/system prompt), tampered severity/node, spoofed source, oversized fields/detail, non-dict events, duplicate flood/replay, restricted-zone routing attempts, blocked-node routing, stale/invalid option verification, insufficient-stock option, audit tamper/reorder detection.

## Known gaps (honest)
- No authentication/authorization on dashboard API.
- No real feed signing/provenance.
- No production secret manager/KMS.
- No rate limiting / WAF / TLS termination config.
- No SBOM/dependency scan in CI (can be added).
- Rule-based injection detection is bypassable by novel attacks.
- SQLite persistence is local/demo-grade; no multi-user concurrency controls.
- Not evaluated for real operational use.
