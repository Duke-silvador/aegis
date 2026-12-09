"""FastAPI dashboard for AEGIS-LOG (synthetic prototype). 
Human approval is the only path that records an approved order."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from aegis import guardian, simulator
from aegis.audit import AuditLog
from aegis.auth import decode_token, require_role, AuthError, dev_mode_enabled
from aegis.orchestrator import run as run_pipeline
from aegis.persistence import init_db, record_approval, record_audit_entries
from aegis.simdata import sample_events

APP_DIR = Path(__file__).resolve().parent
DB_PATH = os.environ.get("AEGIS_DB_PATH", "aegis.db")

app = FastAPI(title="AEGIS-LOG (Synthetic Prototype)", version="0.1.0")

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
        "approved": {},
        "rejected_shipments": {},
        "pending_approvals": {},  # shipment -> {option_index, by}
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
    if req.shipment in s["approved"] or req.shipment in s["rejected_shipments"]:
        raise HTTPException(status_code=409, detail="shipment already decided")
    opts = plans[req.shipment]
    if req.option_index < 0 or req.option_index >= len(opts):
        raise HTTPException(status_code=400, detail="invalid option_index")
    option = opts[req.option_index]
    # HARD RULE: independently re-verify via simulator before recording approval
    blocked = set(s["impact"].get("blocked_nodes", []))
    check = simulator.verify(option, blocked)
    if not check["passed"]:
        s["audit"].record("human_officer", "APPROVAL_BLOCKED", {
            "shipment": req.shipment, "option": option.get("label"), "problems": check["problems"], "by": claims.get("sub")})
        raise HTTPException(status_code=409, detail={"message": "option failed re-verification", "problems": check["problems"]})

    # Two-person rule: first distinct approver creates pending; second distinct approver finalizes.
    pending = s.setdefault("pending_approvals", {})
    existing = pending.get(req.shipment)
    if existing is None or existing.get("option_index") != req.option_index:
        pending[req.shipment] = {"option_index": req.option_index, "by": claims.get("sub"), "label": option.get("label")}
        s["audit"].record("human_officer", "APPROVAL_PENDING", {
            "shipment": req.shipment, "option": option.get("label"), "by": claims.get("sub"), "role": claims.get("role")})
        return {"ok": True, "status": "pending_second_approval", "shipment": req.shipment, "audit_valid": s["audit"].verify()}
    if existing.get("by") == claims.get("sub"):
        raise HTTPException(status_code=409, detail="two-person rule: second distinct approver required")
    # only human approval path records approval
    s["audit"].record("human_officer", "APPROVED", {
        "shipment": req.shipment,
        "option": option.get("label"),
        "warehouse": option.get("warehouse"),
        "path": option.get("path"),
        "approved_by": [existing.get("by"), claims.get("sub")],
    })
    s["approved"][req.shipment] = _serialize_option(option)
    del pending[req.shipment]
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
    if req.shipment in s["approved"] or req.shipment in s["rejected_shipments"]:
        raise HTTPException(status_code=409, detail="shipment already decided")
    s.get("pending_approvals", {}).pop(req.shipment, None)
    s["audit"].record("human_officer", "REJECTED_BY_HUMAN", {"shipment": req.shipment, "reason": req.reason, "by": claims.get("sub")})
    s["rejected_shipments"][req.shipment] = req.reason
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
