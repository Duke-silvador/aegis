# Compliance Alignment (Synthetic Prototype)

**Important:** This document is a **design-alignment map only**. It is **not** a certification, attestation, or claim of compliance with NIST SP 800-53, NIST AI RMF, FedRAMP, FIPS, STIG, IL5, or any other standard. AEGIS-LOG is a synthetic prototype, not a deployed/authorized system.

## NIST SP 800-53 control-family alignment (selected)

| Control family | Alignment intent (prototype) | Concrete code/files | Not implemented / gaps |
|---|---|---|---|
| AC (Access Control) | Role-based access, two-person rule, ABAC labels | `aegis/auth.py` (JWT roles/claims), `api/main.py` (role checks on `/api/state`, `/api/audit`, `/api/approve`, `/api/reject`; dev-only admin reset), `aegis/approvals.py` (shared two-person core), `aegis/policy.py` (ABAC clearance dominates label) | No enterprise IAM/SSO enforcement, no MFA, no session management, no RBAC policy engine, no object/attribute-level authz beyond endpoint role gates; API state is in-memory and single-worker |
| AU (Audit and Accountability) | Tamper-evident, signed audit trail for decisions | `aegis/audit.py` (hash chain + **Ed25519**, explicit `sig_mode`, pinned key), `aegis/crypto_sign.py`, `aegis/approvals.py` (approval/reject pending records), `api/main.py` (`RESET_REQUESTED`, `PERSISTENCE_FAILED`), `aegis/persistence.py` (audit storage) | No centralized immutable log service, no time sync/secure timestamping, no log retention policy, no SIEM integration, no key rotation/HSM |
| IA (Identification and Authentication) | JWT validation with role/clearance claims | `aegis/auth.py`, `api/main.py` `/api/dev/token` dev-only; optional Keycloak in `docker-compose.yml` profile | Dev HS256 fallback exists only when `AEGIS_DEV_AUTH=1` (not for production); no mTLS, no CAC/PIV, no issuer/JWKS hardening for real IdP, no credential lifecycle |
| SC (System and Communications Protection) | Offline mode, guarded inputs, hardened container runtime, single-worker guard | `aegis/feeds/open_meteo.py` (`AEGIS_OFFLINE`), `aegis/explain.py` (offline template-only), `Dockerfile` non-root, `docker-compose.yml` read-only/cap_drop/no-new-privileges, `api/main.py` `ensure_worker_safety()` | No TLS termination config, no FIPS-validated crypto module, no network segmentation, no encrypted DB at rest, no secrets manager/KMS integration, no shared-state backend (therefore single-worker only; `WEB_CONCURRENCY>1` is refused unless shared state is asserted) |
| SI (System and Information Integrity) | Input validation, red-team tests, constraint verification | `aegis/guardian.py` (schema/normalization/injection/flood controls), `aegis/solver.py` + `aegis/simulator.py` (hard constraints + independent re-verification), `aegis/approvals.py` (re-verify before approval), `tests/test_redteam.py`, `tests/test_simulator.py` | Rule-based detection only; no malware scanning, no runtime IDS, no formal verification, no continuous monitoring |
| SR (Supply Chain Risk Management) | SBOM, scans, dependency transparency | `.github/workflows/ci.yml` (CycloneDX SBOM, Hadolint, Trivy, cosign install), `docs/SUPPLY-CHAIN.md`, `requirements*.txt`, `.dockerignore` | No signed provenance/SLSA claim, no dependency pin/lock enforcement, no vendor risk program, no image digest pinning |

## NIST AI RMF function alignment

| AI RMF function | Alignment intent (prototype) | Concrete code/files | Not implemented / gaps |
|---|---|---|---|
| GOVERN | Documented constraints and human accountability | `AGENTS.md`, `README.md` (honest limitations), `docs/THREAT-MODEL.md`, `docs/SECURITY.md`, human-approval-only rule, two-person approval | No organizational governance program, no model governance board, no legal/policy review process |
| MAP | System context and threat mapping documented | `docs/ARCHITECTURE.md`, `docs/THREAT-MODEL.md` (MITRE ATLAS/ATT&CK mapping), `docs/USERS.md` | No formal impact assessment, no real stakeholder harm analysis, synthetic context only |
| MEASURE | Tests/evals for behavior and adversarial cases | `tests/` (unit + red-team + API auth/role matrix + offline + DDIL + signed audit + two-person core + worker guard), `evals/` runner, `aegis/simulator.py` verification | No model performance benchmarks on real data, no bias/fairness evaluation on real populations, no continuous eval pipeline |
| MANAGE | Hard constraints, human approval, fallback modes, audit | `aegis/guardian.py`, `aegis/solver.py` hard constraints, `aegis/approvals.py` two-person + simulator re-verify, `api/main.py` human approval + `PERSISTENCE_FAILED` audit, `aegis/explain.py` display-only, `aegis/ddil.py` degraded-mode queue | No production incident response, no runtime monitoring/alerting, no kill-switch/runbook operations, no authorized deployment controls |

## Remaining honest gaps (summary)

- Identity: dev JWT only; no enterprise IdP/SSO, MFA, or credential lifecycle.
- Authorization: endpoint-level role checks; no object/attribute-level policy engine.
- Audit: no centralized immutable store, secure timestamping, retention policy, SIEM, or HSM/key rotation.
- State: in-memory, **single-worker** API; no shared-state backend ships, and multi-worker startup is refused.
- Supply chain: SBOM and scanners exist, but no lockfile enforcement or signed provenance.
- Detection: rule-based injection defense; not formally verified.
- Evaluation: synthetic data only; not operationally evaluated or accredited.

## Statement

This prototype demonstrates security- and governance-aligned engineering patterns for a synthetic scenario. It should not be represented as certified, accredited, or compliant.
