"""ABAC policy (synthetic labels). Optional OPA backend, Python fallback.
Labels are synthetic only: UNCLASSIFIED-SYNTHETIC, SYNTHETIC-RESTRICTED.
Rule: a user's clearance must dominate the record label to read it."""
from __future__ import annotations

import json
import os
import urllib.request

LABELS = ["UNCLASSIFIED-SYNTHETIC", "SYNTHETIC-RESTRICTED"]
RANK = {label: i for i, label in enumerate(LABELS)}
DEFAULT_LABEL = "UNCLASSIFIED-SYNTHETIC"


def normalize_label(label: str | None) -> str:
    if label in RANK:
        return label
    return DEFAULT_LABEL


def dominates(user_clearance: str | None, record_label: str | None) -> bool:
    """True if user's clearance dominates (>=) record label."""
    u = RANK.get(normalize_label(user_clearance), 0)
    r = RANK.get(normalize_label(record_label), 0)
    return u >= r


def can_read(user_clearance: str | None, record_label: str | None) -> bool:
    # optional OPA backend
    opa = os.environ.get("OPA_URL")
    if opa:
        try:
            return _opa_can_read(opa, user_clearance, record_label)
        except Exception:
            pass  # graceful fallback to local policy
    return dominates(user_clearance, record_label)


def _opa_can_read(opa_url: str, user_clearance: str | None, record_label: str | None) -> bool:
    url = opa_url.rstrip("/") + "/v1/data/aegis/allow"
    body = json.dumps({"input": {"action": "read", "user": {"clearance": normalize_label(user_clearance)},
                                 "resource": {"label": normalize_label(record_label)}}}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    result = payload.get("result")
    if isinstance(result, bool):
        return result
    if isinstance(result, dict):
        return bool(result.get("allow"))
    return dominates(user_clearance, record_label)


def filter_records(records: list[dict], user_clearance: str | None, label_field: str = "classification") -> list[dict]:
    return [r for r in records if can_read(user_clearance, r.get(label_field, DEFAULT_LABEL))]


def classify(record_type: str, data: dict | None = None) -> str:
    """Simple synthetic classification policy."""
    data = data or {}
    # example: raw unvetted/guardian-rejected intel can be marked restricted-synthetic
    if record_type in {"REJECTED", "guardian_rejected", "raw_intel"}:
        return "SYNTHETIC-RESTRICTED"
    return DEFAULT_LABEL
