"""FastAPI dashboard for AEGIS-LOG (synthetic prototype). 
Human approval is the only path that records an approved order."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from aegis.approvals import ApprovalError
from aegis.audit import AuditLog
from aegis.auth import decode_token, require_role, AuthError, dev_mode_enabled
from aegis.orchestrator import run as run_pipeline
from aegis.persistence import init_db, record_approval, record_audit_entries
from aegis.simdata import sample_events, NODES, NODE_COORDS, NODE_LAYOUT, EDGES, DESTINATION

APP_DIR = Path(__file__).resolve().parent
DB_PATH = os.environ.get("AEGIS_DB_PATH", "aegis.db")

SHARED_BACKENDS = {"redis", "postgres", "postgresql"}


def ensure_worker_safety(env=None) -> None:
    """Refuse multi-worker startup unless shared state is explicitly configured.

    API plans and approval state live in a module-level in-memory dict. Multiple
    workers would diverge and break the two-person/audit guarantees.
    """
    env = os.environ if env is None else env
    raw = str(env.get("WEB_CONCURRENCY", "1")).strip() or "1"
    try:
        workers = int(raw)
    except ValueError:
        workers = 1
    if workers <= 1:
        return
    backend = (env.get("AEGIS_SHARED_STATE_BACKEND") or "").strip().lower()
    url = (env.get("AEGIS_SHARED_STATE_URL") or "").strip()
    if backend in SHARED_BACKENDS and url:
        return
    raise RuntimeError(
        f"WEB_CONCURRENCY={workers} requires a shared state backend; "
        "AEGIS-LOG state is in-memory and single-worker only. Set "
        "AEGIS_SHARED_STATE_BACKEND (redis|postgres|postgresql) and "
        "AEGIS_SHARED_STATE_URL, or run one worker."
    )


ensure_worker_safety()


@asynccontextmanager
async def _lifespan(app):
    ensure_worker_safety()
    yield


app = FastAPI(title="AEGIS-LOG (Synthetic Prototype)", version="0.1.0", lifespan=_lifespan)

STATE: dict[str, Any] = {}

READ_ROLES = ["viewer", "planner", "approver", "auditor", "admin"]
APPROVER_ROLES = ["approver", "admin"]


class ApproveRequest(BaseModel):
    shipment: str = Field(..., min_length=1, max_length=64)
    option_index: int = Field(..., ge=0, le=20)


class RejectRequest(BaseModel):
    shipment: str = Field(..., min_length=1, max_length=64)
    reason: str = Field("rejected by officer", min_length=1, max_length=500)


def _db():
    return init_db(DB_PATH)


def _auth(authorization: str | None, allowed_roles: list[str]) -> dict[str, Any]:
    # Auth required. Dev-mode HS256 fallback only when AEGIS_DEV_AUTH=1.
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = decode_token(token)
    except AuthError as e:
        raise HTTPException(status_code=401, detail=str(e))
    try:
        require_role(claims, allowed_roles)
    except AuthError as e:
        raise HTTPException(status_code=403, detail=str(e))
    return claims


def _fresh_state(audit: AuditLog | None = None) -> dict[str, Any]:
    res = run_pipeline(events=sample_events(), approver=None, audit=audit)
    audit = res["audit"]
    rejected = [e for e in audit.entries if e.get("action") == "REJECTED" and e.get("agent") == "guardian"]
    return {
        "events": sample_events(),
        "disruptions": res["disruptions"],
        "impact": res["impact"],
        "plans": res["plans"],
        "approved": res["approved"],
        "rejected_shipments": res["rejected_shipments"],
        "pending_approvals": res["pending_approvals"],  # shipment -> {option_index, by}
        "approval_gate": res["approval_gate"],
        "audit": audit,
        "guardian_rejected": rejected,
    }


def _get_state() -> dict[str, Any]:
    if not STATE:
        STATE.update(_fresh_state())
    return STATE


def _serialize_option(o: dict[str, Any]) -> dict[str, Any]:
    keep = ["label", "warehouse", "niin", "qty", "path", "hours", "cost_k", "risk", "verified", "substituted_for", "robust"]
    return {k: o[k] for k in keep if k in o}


def _map_payload(blocked_nodes) -> dict[str, Any]:
    """Offline map data (synthetic coords + arcs). No external tiles or geocoding."""
    blocked = set(blocked_nodes or [])
    nodes = []
    for name, kind in NODES.items():
        coords = NODE_COORDS.get(name, {})
        layout = NODE_LAYOUT.get(name, (0, 0))
        nodes.append({
            "id": name,
            "kind": kind,
            "lat": coords.get("lat"),
            "lon": coords.get("lon"),
            "x": layout[0],
            "y": layout[1],
            "blocked": name in blocked,
        })
    edges = [
        {"from": a, "to": b, "mode": mode, "restricted": bool(restricted)}
        for a, b, mode, _h, _c, _r, restricted in EDGES
    ]
    return {"nodes": nodes, "edges": edges, "destination": DESTINATION}


@app.get("/", response_class=HTMLResponse)
def index():
    html = (APP_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html)


@app.get("/api/state")
def get_state(authorization: str | None = Header(default=None)):
    _auth(authorization, READ_ROLES)
    s = _get_state()
    audit = s["audit"]
    plans = {ship: [_serialize_option(o) for o in opts] for ship, opts in s["plans"].items()}
    return {
        "disruptions": s["disruptions"],
        "impact": s["impact"],
        "plans": plans,
        "approved": s["approved"],
        "rejected_shipments": s["rejected_shipments"],
        "pending_approvals": {k: {"option_index": v["option_index"], "by": v["by"]} for k, v in s.get("pending_approvals", {}).items()},
        "guardian_rejected": [
            {"event": e["data"].get("event"), "reasons": e["data"].get("reasons", []), "trust": e["data"].get("trust")}
            for e in s["guardian_rejected"]
        ],
        "map": _map_payload(s["impact"].get("blocked_nodes", [])),
        "audit_valid": audit.verify(),
        "audit_count": len(audit.entries),
        "dev_auth_enabled": dev_mode_enabled(),
    }


@app.post("/api/approve")
def approve(req: ApproveRequest, authorization: str | None = Header(default=None)):
    claims = _auth(authorization, APPROVER_ROLES)
    s = _get_state()
    plans = s["plans"]
    if req.shipment not in plans:
        raise HTTPException(status_code=404, detail="unknown shipment")
    gate = s["approval_gate"]
    try:
        outcome = gate.approve(req.shipment, req.option_index, plans[req.shipment],
                               claims.get("sub"), claims.get("role"))
    except ApprovalError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    if outcome["status"] == "pending_second_approval":
        return {"ok": True, "status": "pending_second_approval", "shipment": req.shipment,
                "audit_valid": s["audit"].verify()}
    option = outcome["approved"]
    # keep the API-facing shape stable
    s["approved"][req.shipment] = _serialize_option(option)
    # persist
    persisted = False
    try:
        conn = _db()
        try:
            record_approval(conn, req.shipment, option.get("label", ""), option, audit_hash=s["audit"].entries[-1]["hash"])
            record_audit_entries(conn, s["audit"].entries)
        finally:
            conn.close()
        persisted = True
    except Exception as e:
        # Persistence failure must not fake success; record it visibly in the authoritative audit.
        s["audit"].record("persistence", "PERSISTENCE_FAILED", {
            "shipment": req.shipment,
            "option": option.get("label"),
            "error": f"{type(e).__name__}: {e}",
        })
    return {"ok": True, "status": "approved", "shipment": req.shipment,
            "approved": _serialize_option(option), "persisted": persisted,
            "audit_valid": s["audit"].verify()}


@app.post("/api/reject")
def reject(req: RejectRequest, authorization: str | None = Header(default=None)):
    claims = _auth(authorization, APPROVER_ROLES)
    s = _get_state()
    if req.shipment not in s["plans"]:
        raise HTTPException(status_code=404, detail="unknown shipment")
    try:
        s["approval_gate"].reject(req.shipment, req.reason, claims.get("sub"))
    except ApprovalError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    return {"ok": True, "shipment": req.shipment, "audit_valid": s["audit"].verify()}


@app.get("/api/audit")
def get_audit(authorization: str | None = Header(default=None)):
    _auth(authorization, READ_ROLES)
    s = _get_state()
    audit = s["audit"]
    return {"valid": audit.verify(), "count": len(audit.entries), "entries": audit.entries[-100:]}


class DevTokenRequest(BaseModel):
    sub: str = Field(..., min_length=1, max_length=64)
    role: str = Field("approver", min_length=1, max_length=32)
    clearance: str = Field("SYNTHETIC-RESTRICTED", min_length=1, max_length=64)


@app.post("/api/dev/token")
def dev_token(req: DevTokenRequest):
    # Local dev-only helper. Disabled unless AEGIS_DEV_AUTH=1.
    if not dev_mode_enabled():
        raise HTTPException(status_code=404, detail="dev auth disabled")
    if req.role not in set(READ_ROLES):
        raise HTTPException(status_code=400, detail="invalid role")
    from aegis.auth import issue_dev_token
    token = issue_dev_token(req.sub, req.role, req.clearance)
    return {"token": token, "role": req.role, "sub": req.sub, "clearance": req.clearance, "dev_only": True}


@app.post("/api/reset")
def reset(authorization: str | None = Header(default=None)):
    # Dev-only admin operation. Disabled entirely outside dev mode.
    if not dev_mode_enabled():
        raise HTTPException(status_code=404, detail="reset disabled")
    claims = _auth(authorization, ["admin"])
    s = _get_state()
    audit = s["audit"]
    audit.record("admin", "RESET_REQUESTED", {
        "by": claims.get("sub"), "before_audit_count": len(audit.entries)})
    STATE.clear()
    STATE.update(_fresh_state(audit=audit))
    return {"ok": True, "audit_count": len(STATE["audit"].entries)}
