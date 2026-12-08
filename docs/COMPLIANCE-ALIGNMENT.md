# Compliance Alignment (Synthetic Prototype)

**Important:** This document is a **design-alignment map only**. It is **not** a certification, attestation, or claim of compliance with NIST SP 800-53, NIST AI RMF, FedRAMP, FIPS, STIG, IL5, or any other standard. AEGIS-LOG is a synthetic prototype, not a deployed/authorized system.

## NIST SP 800-53 control-family alignment (selected)

| Control family | Alignment intent (prototype) | Concrete code/files | Not implemented / gaps |
|---|---|---|---|
| AC (Access Control) | Role-based access, two-person rule, ABAC labels | `aegis/auth.py` (JWT roles/claims), `api/main.py` (role checks, two-person approval), `aegis/policy.py` (ABAC clearance dominates label) | No enterprise IAM/SSO enforcement, no MFA, no session management, no RBAC policy engine in production, no object-level authz on all endpoints |
| AU (Audit and Accountability) | Tamper-evident, signed audit trail for decisions | `aegis/audit.py` (hash chain + Ed25519 signatures), `aegis/crypto_sign.py`, `api/main.py` (approval/reject recorded), `aegis/persistence.py` (audit storage) | No centralized immutable log service, no time sync/secure timestamping, no log retention policy, no SIEM integration, no key rotation/HSM |
| IA (Identification and Authentication) | JWT validation with role/clearance claims | `aegis/auth.py`, `api/main.py` `/api/dev/token` dev-only; optional Keycloak in `docker-compose.yml` profile | Dev HS256 fallback exists only when `AEGIS_DEV_AUTH=1` (not for production); no mTLS, no CAC/PIV, no issuer/JWKS hardening for real IdP, no credential lifecycle |
| SC (System and Communications Protection) | Offline mode, guarded inputs, hardened container runtime | `aegis/feeds/open_meteo.py` (`AEGIS_OFFLINE`), `aegis/explain.py` (offline template-only), `Dockerfile` non-root, `docker-compose.yml` read-only/cap_drop/no-new-privileges | No TLS termination config, no FIPS-validated crypto module, no network segmentation, no encrypted DB at rest, no secrets manager/KMS integration |
| SI (System and Information Integrity) | Input validation, red-team tests, constraint verification | `aegis/guardian.py` (schema/normalization/injection/flood controls), `aegis/solver.py` + `aegis/simulator.py` (hard constraints + re-verification), `tests/test_redteam.py` | Rule-based detection only; no malware scanning, no runtime IDS, no formal verification, no continuous monitoring |
| SR (Supply Chain Risk Management) | SBOM, scans, dependency transparency | `.github/workflows/ci.yml` (CycloneDX SBOM, Hadolint, Trivy, cosign install), `docs/SUPPLY-CHAIN.md`, `requirements*.txt`, `.dockerignore` | No signed provenance/SLSA claim, no dependency pin/lock enforcement, no vendor risk program, no image digest pinning |

## NIST AI RMF function alignment

| AI RMF function | Alignment intent (prototype) | Concrete code/files | Not implemented / gaps |
|---|---|---|---|
| GOVERN | Documented constraints and human accountability | `AGENTS.md`, `README.md` (honest limitations), `docs/THREAT-MODEL.md`, `docs/SECURITY.md`, human-approval-only rule | No organizational governance program, no model governance board, no legal/policy review process |
| MAP | System context and threat mapping documented | `docs/ARCHITECTURE.md`, `docs/THREAT-MODEL.md` (MITRE ATLAS/ATT&CK mapping), `docs/USERS.md` | No formal impact assessment, no real stakeholder harm analysis, synthetic context only |
| MEASURE | Tests/evals for behavior and adversarial cases | `tests/` (unit + red-team + API + offline + DDIL + signed audit), `evals/` runner, `aegis/simulator.py` verification | No model performance benchmarks on real data, no bias/fairness evaluation on real populations, no continuous eval pipeline |
| MANAGE | Hard constraints, human approval, fallback modes, audit | `aegis/guardian.py`, `aegis/solver.py` hard constraints, `api/main.py` human approval + simulator re-verify + two-person rule, `aegis/explain.py` display-only, `aegis/ddil.py` degraded-mode queue | No production incident response, no runtime monitoring/alerting, no kill-switch/runbook operations, no authorized deployment controls |

## Statement
This prototype demonstrates security- and governance-aligned engineering patterns for a synthetic scenario. It should not be represented as certified, accredited, or compliant.
