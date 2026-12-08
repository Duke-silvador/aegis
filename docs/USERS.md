# USERS / Operator Guide (Synthetic Prototype)

**Not a real military system.** Synthetic demo only.

## Roles (demo)
- **Viewer**: can view dashboard/state (no approval actions).
- **Approver**: can approve/reject options (JWT role `approver`).
- **Admin**: can approve/reject (JWT role `admin`).

## Human approval (two-person rule)
1. Obtain a JWT with role `approver`/`admin` and a subject identity (`sub`).
2. First approver submits approval for a shipment option -> recorded as `APPROVAL_PENDING`.
3. A **different** approver submits the same option -> simulator re-verifies, then `APPROVED` is recorded in audit.
4. Same approver cannot satisfy both steps.

## Local dev auth (offline-safe)
- Set `AEGIS_DEV_AUTH=1` and (optionally) `AEGIS_JWT_SECRET`.
- Use dashboard "Dev token" button or `POST /api/dev/token` to issue a local token.
- Dev token endpoint is disabled unless `AEGIS_DEV_AUTH=1`.

## Air-gapped mode
- Set `AEGIS_OFFLINE=1`.
- External network feeds are disabled (Open-Meteo returns offline synthetic event).
- Explainer uses deterministic template only (no outbound LLM calls).

## Safety boundaries
- Guardian validates every inbound event before use.
- Solver never uses restricted/blocked/capacity-infeasible edges.
- LLM output is display-only and never feeds solver/orders.
- Only human approval path records `APPROVED`, and API re-verifies via simulator before approval.
