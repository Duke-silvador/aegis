"""STIX 2.1 ingest (synthetic). Parses STIX bundles into AEGIS event schema.
All produced events MUST still pass guardian validation before use."""
from __future__ import annotations

import json
from typing import Any

# Synthetic sample bundle (no real threat intel)
SAMPLE_STIX_BUNDLE = {
    "type": "bundle",
    "id": "bundle--11111111-1111-4111-8111-111111111111",
    "objects": [
        {
            "type": "indicator",
            "spec_version": "2.1",
            "id": "indicator--22222222-2222-4222-8222-222222222222",
            "created": "2026-01-01T00:00:00Z",
            "modified": "2026-01-01T00:00:00Z",
            "name": "Synthetic port malware indicator",
            "description": "Synthetic indicator of ransomware activity affecting port operations.",
            "pattern": "[file:name = 'ransomware.exe']",
            "pattern_type": "stix",
            "valid_from": "2026-01-01T00:00:00Z",
            "confidence": 80,
            "x_aegis_node": "PORT_X",
            "x_aegis_severity": 0.8,
        },
        {
            "type": "attack-pattern",
            "spec_version": "2.1",
            "id": "attack-pattern--33333333-3333-4333-8333-333333333333",
            "created": "2026-01-01T00:00:00Z",
            "modified": "2026-01-01T00:00:00Z",
            "name": "Synthetic disruption of logistics node",
            "description": "Synthetic attack pattern describing disruption of a logistics node.",
            "x_aegis_node": "PORT_Y",
            "x_aegis_severity": 0.5,
        },
    ],
}


def _severity_from_obj(obj: dict[str, Any]) -> float:
    if "x_aegis_severity" in obj:
        try:
            sev = float(obj["x_aegis_severity"])
            return max(0.0, min(1.0, sev))
        except Exception:
            pass
    conf = obj.get("confidence")
    if isinstance(conf, (int, float)) and not isinstance(conf, bool):
        return max(0.0, min(1.0, float(conf) / 100.0))
    return 0.5


def _node_from_obj(obj: dict[str, Any], node_map: dict[str, str] | None, default_node: str) -> str:
    if isinstance(obj.get("x_aegis_node"), str) and obj["x_aegis_node"]:
        return obj["x_aegis_node"]
    if node_map and obj.get("id") in node_map:
        return node_map[obj["id"]]
    return default_node


def _event_type(obj: dict[str, Any]) -> str:
    t = obj.get("type")
    if t == "indicator":
        return "cyberattack"
    if t == "attack-pattern":
        return "cyberattack"
    return "intel"


def stix_bundle_to_events(bundle: dict[str, Any], node_map: dict[str, str] | None = None,
                          default_node: str = "PORT_X", source: str = "cisa_feed") -> list[dict[str, Any]]:
    """Convert STIX 2.1 bundle objects (indicator/attack-pattern) to raw AEGIS events.
    Caller must pass events through guardian.filter_events/check_event."""
    if not isinstance(bundle, dict) or bundle.get("type") != "bundle":
        return []
    objs = bundle.get("objects")
    if not isinstance(objs, list):
        return []
    events: list[dict[str, Any]] = []
    for obj in objs:
        if not isinstance(obj, dict):
            continue
        if obj.get("type") not in {"indicator", "attack-pattern"}:
            continue
        name = str(obj.get("name", "STIX object"))[:120]
        desc = str(obj.get("description", ""))[:500]
        detail = f"STIX {obj.get('type')}: {name}. {desc}".strip()
        events.append({
            "id": str(obj.get("id", "stix-unknown"))[:64],
            "source": source,
            "type": _event_type(obj),
            "node": _node_from_obj(obj, node_map, default_node),
            "severity": _severity_from_obj(obj),
            "detail": detail,
        })
    return events


def load_bundle_json(text: str) -> dict[str, Any]:
    return json.loads(text)
