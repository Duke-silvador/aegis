# Supply Chain Hardening (Prototype)

**Status:** design/CI controls for a synthetic prototype. This is **not** a certification or compliance claim.

## What is implemented

- **SBOM (CycloneDX):** CI generates `sbom.cdx.json` via `cyclonedx-py environment` and uploads it as a build artifact.
  - Local: `.venv\Scripts\cyclonedx-py.exe environment --output-format JSON --output-file sbom.cdx.json`
- **SAST/build checks:** CI runs `python -m compileall` and full unit tests.
- **Container lint:** Hadolint runs against `Dockerfile` in CI.
- **Vulnerability scan:** Trivy scans the built image in CI (reports HIGH/CRITICAL; does not claim zero risk).
- **Image signing (cosign):** Cosign is installed in CI. Keyless signing is configured for GitHub Actions OIDC (`id-token: write`) but requires pushing the image to a registry to sign by digest. CI documents the command:
  - `cosign sign --yes ghcr.io/<owner>/aegis@<digest>`
- **Docker hardening (runtime):** multi-stage build, non-root user (`10001`), minimal runtime, read-only root filesystem (`read_only: true`), `tmpfs` for `/tmp`, all Linux capabilities dropped (`cap_drop: [ALL]`), `no-new-privileges`.
- **Secrets:** no secrets committed; `.env` gitignored; keys loaded from env/file.

## Honest gaps / not implemented
- No signed commits enforcement (repo policy).
- No SLSA provenance/attestation level claim.
- No vulnerability remediation SLA; Trivy findings are reported, not auto-fixed.
- No private registry, no image pinning by digest in compose (uses local build).
- Cosign signature is not produced in CI unless image is pushed to registry.
- Distroless base was evaluated; runtime uses hardened `python:3.12-slim` multi-stage for compatibility with this prototype.

## Files
- `.github/workflows/ci.yml` - CI (tests, SBOM, hadolint, Trivy, cosign install)
- `Dockerfile` - hardened multi-stage, non-root
- `docker-compose.yml` - read-only fs, dropped caps, no-new-privileges
- `.dockerignore` - excludes secrets/dev artifacts from build context
