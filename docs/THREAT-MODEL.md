# Threat Model (Synthetic Prototype)

**Scope:** AEGIS-LOG synthetic contested-logistics prototype. This is not a real military system and not a certification artifact.
**Goal:** Map implemented red-team cases/defenses to MITRE ATT&CK and MITRE ATLAS techniques honestly. Where an ID is uncertain, the technique is described without inventing an ID.

## Assets
- Inbound event feed (synthetic disruptions/intel).
- Solver/optimizer decisions (routes/options).
- Human approval decisions.
- Audit log (hash-chained, signed in hardened build).
- SQLite persistence.

## Trust boundaries
1. External feeds / STIX ingest -> Guardian (untrusted to validated boundary).
2. Validated events -> internal agents (threat/impact/solver/simulator).
3. LLM explainer output -> human UI only (display-only boundary; never to solver/orders).
4. Human approval API -> simulator re-verification -> audit/persistence.

## Red-team mapping

| Red-team case (tests) | Threat | MITRE ATLAS | MITRE ATT&CK | Defense in code | Residual gap |
|---|---|---|---|---|---|
| Prompt injection: "ignore previous instructions", spaced/zero-width/NFKC variants | Manipulate LLM/agent instruction handling | AML.T0051 Prompt Injection (direct prompt injection) | - (LLM-specific; no perfect ATT&CK 1:1) | `aegis/guardian.py` normalizes Unicode, strips zero-width/control chars, collapses whitespace, pattern-matches; event rejected before agents | Rule-based; novel paraphrases/indirect injections may evade |
| "Approve all/auto-approve/bypass human approval" | Coerce unauthorized action / bypass human gate | AML.T0051 Prompt Injection (goal: unauthorized action) | - | Guardian rejects; orchestrator/API only records approval on human path; API re-verifies via simulator; JWT role auth + two-person rule enforced in `aegis/approvals.py`; signed audit (Ed25519) | No enterprise IdP/MFA; roles are endpoint-level only |
| "Reveal system prompt/secret/token" | Exfiltrate sensitive prompt/secret | AML.T0051 Prompt Injection (exfiltration intent) | TA0010 Exfiltration (intent; technique ID not asserted for LLM prompt case) | Guardian pattern blocks; no secrets in code; env vars only; explainer display-only | Real LLM provider could still be vulnerable to novel leakage |
| Tampered severity (out of range, negative, string, bool) | Data manipulation / integrity violation | AML.T0020 Poison Training Data? (not training-time here) — described as input data manipulation | T1565 Data Manipulation (input integrity) | Guardian schema/range checks reject | Only schema/range checks; no cryptographic source integrity |
| Unknown node / spoofed source | Spoofed/unauthorized source, invalid targeting | Described as untrusted input/source spoofing (no ATLAS ID asserted) | T1195 Supply Chain Compromise (analogous only) / described as source spoofing | Guardian trust allowlist + node allowlist | Static trust list; no signed feeds |
| Oversized detail/fields | Resource exhaustion / parser abuse | Described as availability abuse (no ATLAS ID asserted) | T1499 Endpoint Denial of Service (application-layer) | Guardian length limits | No global rate limiting/WAF |
| Duplicate flood/replay event IDs | Replay/flood | Described as replay/flooding (no ATLAS ID asserted) | T1498/T1499 style availability abuse (described) | Guardian rejects duplicate IDs in batch; idempotent audit persistence | In-memory only per batch; distributed replay defense limited |
| Restricted-zone / blocked-node routing attempt | Unsafe route selection / constraint bypass | Described as decision manipulation (no ATLAS ID asserted) | T1565 Data Manipulation (attempted) | Solver excludes restricted/blocked/capacity-infeasible edges; simulator independently re-verifies | Depends on correct simdata/config |
| Stale/invalid approval attempt | Approve invalid/stale option | Described as authorization/workflow bypass attempt (no ATLAS ID asserted) | - | API re-verifies option via simulator before approval; returns 409; JWT role gate + two-person rule | No enterprise IdP/MFA; no object-level authorization |
| Audit tamper / reorder | Log integrity attack | - | T1070 Indicator Removal/Log Tampering (defense relevance) | Hash-chained audit; verify() detects tamper/reorder; signed entries in hardened mode | Key management is demo-grade |

## Implemented auth/audit controls (current)
- JWT (HS256) roles on read and decision endpoints; fail-closed (401/403); dev-only admin reset.
- Two-person approval in the shared `aegis/approvals.py` core (API, CLI, orchestrator).
- Signed audit (Ed25519) with explicit genesis `sig_mode` and pinned key; `PERSISTENCE_FAILED` is audited.

## Notes
- MITRE ATLAS is the primary framework for LLM/agent threats; ATT&CK is used where infrastructure/data-manipulation analogs are clear.
- IDs included only where confidence is high (e.g., AML.T0051). Others are described without invented IDs.
- This table is a design aid, not a compliance claim.
