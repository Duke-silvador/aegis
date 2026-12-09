"""Shared human-approval core.

The two-person rule lives here so the API, CLI, and orchestrator cannot diverge.
Only this core records APPROVAL_PENDING / APPROVED / REJECTED_BY_HUMAN in the audit log.
The API adds persistence on top; persistence failures never turn into approvals.
"""
from __future__ import annotations

from typing import Any

from . import simulator


class ApprovalError(Exception):
    """Approval rejected by a business rule. status_code maps to HTTP for the API."""

    def __init__(self, status_code: int, detail: Any):
        self.status_code = status_code
        self.detail = detail
        super().__init__(str(detail))


class TwoPersonApproval:
    def __init__(self, audit, blocked_nodes=None):
        self.audit = audit
        self.blocked = set(blocked_nodes or [])
        self.pending: dict[str, dict[str, Any]] = {}
        self.approved: dict[str, dict[str, Any]] = {}
        self.rejected: dict[str, str] = {}

    def _require_actor(self, actor: str | None) -> str:
        if not actor or not str(actor).strip():
            raise ApprovalError(401, "approver identity required")
        return str(actor)

    def _require_undecided(self, shipment: str) -> None:
        if shipment in self.approved or shipment in self.rejected:
            raise ApprovalError(409, "shipment already decided")

    def approve(self, shipment: str, option_index: int, options: list[dict[str, Any]],
                actor: str, role: str | None = None) -> dict[str, Any]:
        actor = self._require_actor(actor)
        self._require_undecided(shipment)
        if (isinstance(option_index, bool) or not isinstance(option_index, int)
                or option_index < 0 or option_index >= len(options)):
            raise ApprovalError(400, "invalid option_index")
        option = options[option_index]

        # HARD RULE: independently re-verify via simulator before recording any approval step.
        check = simulator.verify(option, self.blocked)
        if not check["passed"]:
            self.audit.record("human_officer", "APPROVAL_BLOCKED", {
                "shipment": shipment, "option": option.get("label"),
                "problems": check["problems"], "by": actor})
            raise ApprovalError(409, {"message": "option failed re-verification",
                                      "problems": check["problems"]})

        existing = self.pending.get(shipment)
        if existing is None or existing.get("option_index") != option_index:
            self.pending[shipment] = {
                "option_index": option_index, "by": actor, "label": option.get("label")}
            self.audit.record("human_officer", "APPROVAL_PENDING", {
                "shipment": shipment, "option": option.get("label"),
                "by": actor, "role": role})
            return {"status": "pending_second_approval", "shipment": shipment}
        if existing.get("by") == actor:
            raise ApprovalError(409, "two-person rule: second distinct approver required")

        self.audit.record("human_officer", "APPROVED", {
            "shipment": shipment,
            "option": option.get("label"),
            "warehouse": option.get("warehouse"),
            "path": option.get("path"),
            "approved_by": [existing.get("by"), actor],
        })
        self.approved[shipment] = option
        del self.pending[shipment]
        return {"status": "approved", "shipment": shipment, "approved": option}

    def reject(self, shipment: str, reason: str, actor: str) -> dict[str, Any]:
        actor = self._require_actor(actor)
        self._require_undecided(shipment)
        self.pending.pop(shipment, None)
        self.audit.record("human_officer", "REJECTED_BY_HUMAN", {
            "shipment": shipment, "reason": reason, "by": actor})
        self.rejected[shipment] = reason
        return {"status": "rejected", "shipment": shipment, "reason": reason}
