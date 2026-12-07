"""FastAPI dashboard for AEGIS-LOG (synthetic prototype). 
Human approval is the only path that records an approved order."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from aegis import guardian, simulator
from aegis.audit import AuditLog
from aegis.orchestrator import run as run_pipeline
from aegis.persistence import init_db, record_approval, record_audit_entries
from aegis.simdata import sample_events

APP_DIR = Path(__file__).resolve().parent
DB_PATH = os.environ.get("AEGIS_DB_PATH", "aegis.db")

app = FastAPI(title="AEGIS-LOG (Synthetic Prototype)", version="0.1.0")

STATE: dict[str, Any] = {}


class ApproveRequest(BaseModel):
    shipment: str = Field(..., min_length=1, max_length=64)
    option_index: int = Field(..., ge=0, le=20)


class RejectRequest(BaseModel):
    shipment: str = Field(..., min_length=1, max_length=64)
    reason: str = Field("rejected by officer", min_length=1, max_length=500)


def _db():
    return init_db(DB_PATH)


def _fresh_state() -> dict[str, Any]:
    audit = AuditLog()
    res = run_pipeline(events=sample_events(), approver=None)
    # run_pipeline creates its own audit; use it
    audit = res["audit"]
    rejected = [e for e in audit.entries if e.get("action") == "REJECTED" and e.get("agent") == "guardian"]
    return {
        "events": sample_events(),
        "disruptions": res["disruptions"],
        "impact": res["impact"],
        "plans": res["plans"],
        "approved": {},
        "rejected_shipments": {},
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
def get_state():
    s = _get_state()
    audit = s["audit"]
    plans = {ship: [_serialize_option(o) for o in opts] for ship, opts in s["plans"].items()}
    return {
        "disruptions": s["disruptions"],
        "impact": s["impact"],
        "plans": plans,
        "approved": s["approved"],
        "rejected_shipments": s["rejected_shipments"],
        "guardian_rejected": [
            {"event": e["data"].get("event"), "reasons": e["data"].get("reasons", []), "trust": e["data"].get("trust")}
            for e in s["guardian_rejected"]
        ],
        "audit_valid": audit.verify(),
        "audit_count": len(audit.entries),
    }


@app.post("/api/approve")
def approve(req: ApproveRequest):
    s = _get_state()
    plans = s["plans"]
    if req.shipment not in plans:
        raise HTTPException(status_code=404, detail="unknown shipment")
    opts = plans[req.shipment]
    if req.option_index < 0 or req.option_index >= len(opts):
        raise HTTPException(status_code=400, detail="invalid option_index")
    option = opts[req.option_index]
    # HARD RULE: independently re-verify via simulator before recording approval
    blocked = set(s["impact"].get("blocked_nodes", []))
    check = simulator.verify(option, blocked)
    if not check["passed"]:
        s["audit"].record("human_officer", "APPROVAL_BLOCKED", {
            "shipment": req.shipment, "option": option.get("label"), "problems": check["problems"]})
        raise HTTPException(status_code=409, detail={"message": "option failed re-verification", "problems": check["problems"]})
    # only human approval path records approval
    s["audit"].record("human_officer", "APPROVED", {
        "shipment": req.shipment,
        "option": option.get("label"),
        "warehouse": option.get("warehouse"),
        "path": option.get("path"),
    })
    s["approved"][req.shipment] = _serialize_option(option)
    # persist
    try:
        conn = _db()
        try:
            record_approval(conn, req.shipment, option.get("label", ""), option, audit_hash=s["audit"].entries[-1]["hash"])
            record_audit_entries(conn, s["audit"].entries)
        finally:
            conn.close()
    except Exception:
        # persistence failure must not fake approval; audit is already in-memory and authoritative for this session
        pass
    return {"ok": True, "shipment": req.shipment, "approved": _serialize_option(option), "audit_valid": s["audit"].verify()}


@app.post("/api/reject")
def reject(req: RejectRequest):
    s = _get_state()
    if req.shipment not in s["plans"]:
        raise HTTPException(status_code=404, detail="unknown shipment")
    s["audit"].record("human_officer", "REJECTED_BY_HUMAN", {"shipment": req.shipment, "reason": req.reason})
    s["rejected_shipments"][req.shipment] = req.reason
    return {"ok": True, "shipment": req.shipment, "audit_valid": s["audit"].verify()}


@app.get("/api/audit")
def get_audit():
    s = _get_state()
    audit = s["audit"]
    return {"valid": audit.verify(), "count": len(audit.entries), "entries": audit.entries[-100:]}


@app.post("/api/reset")
def reset():
    STATE.clear()
    STATE.update(_fresh_state())
    return {"ok": True}
