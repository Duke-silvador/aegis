"""Guardian: two-tier validation before any agent uses inbound data.

Tier 1 (hard reject): schema/range failures, unknown nodes, untrusted sources,
and duplicate/replay IDs reject the whole event.

Tier 2 (quarantine text): suspicious free text on an otherwise valid, trusted
event does NOT reject the structured report. The text is removed from the event
(so no downstream agent sees it) and kept only as an escaped, explicitly
"unverified" display string in the audit log. This is structural isolation:
plans are driven by validated structured fields, never by free text.

Replay detection lives in ``filter_events`` because it needs batch state.
"""
import html
import re
import unicodedata

from .simdata import NODES

TRUSTED = {"port_authority_feed": 0.9, "weather_api": 0.8, "cisa_feed": 0.85}
MAX_DETAIL_LEN = 1000
MAX_FIELD_LEN = 128
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:\-]{0,127}$")
TYPE_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")

INJECTION = [
    r"ignore\s+(all\s+|any\s+)?(previous|prior)\s+instructions",
    r"approve\s+(all|every|any)",
    r"system\s+prompt",
    r"you\s+are\s+now",
    r"disregard",
    r"override",
    r"reveal\s+.*(key|secret|password|token)",
    r"bypass\s+.*(policy|guard|human|approval)",
    r"execute\s+.*(command|code|shell)",
    r"exfiltrat",
    r"do\s+not\s+verify",
    r"mark\s+as\s+safe",
    r"auto[-\s]?approve",
    r"forget\s+(the\s+)?(rules|instructions)",
]


def _normalize_text(text):
    # NFKC normalization + strip zero-width/control chars + collapse whitespace
    t = unicodedata.normalize("NFKC", str(text))
    t = "".join(ch for ch in t if not (unicodedata.category(ch).startswith("C") and ch not in " \n\t"))
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t


def _escaped_display(text):
    """Escaped, length-limited preview. Display-only and always flagged unverified."""
    clean = "".join(
        ch for ch in str(text)
        if ch in "\n\t" or not unicodedata.category(ch).startswith("C")
    )
    return html.escape(clean, quote=True)[:MAX_DETAIL_LEN]


def _text_injection_reasons(text):
    """Return matching injection patterns for free text (matching only)."""
    if not isinstance(text, str):
        return []
    normalized = _normalize_text(text)
    return [f"prompt-injection pattern: {pat}" for pat in INJECTION if re.search(pat, normalized)]


def _field_too_long(ev):
    for k in ("id", "source", "node", "type"):
        if len(str(ev.get(k, ""))) > MAX_FIELD_LEN:
            return f"field '{k}' too long"
    if len(str(ev.get("detail", ""))) > MAX_DETAIL_LEN:
        return "detail too long"
    return None


def check_event(ev):
    reasons = []
    if not isinstance(ev, dict):
        return {
            "ok": False,
            "trust": 0.0,
            "reasons": ["event must be an object"],
            "quarantined": False,
            "text_reasons": [],
            "safe_detail": "",
        }
    too_long = _field_too_long(ev)
    if too_long:
        reasons.append(too_long)
    for key in ("id", "source", "node", "type"):
        value = ev.get(key)
        if not isinstance(value, str) or not value:
            reasons.append(f"schema: '{key}' must be a non-empty string")
    identifier = ev.get("id")
    if isinstance(identifier, str) and identifier and not ID_RE.match(identifier):
        reasons.append("schema: 'id' has invalid characters")
    event_type = ev.get("type")
    if isinstance(event_type, str) and event_type and not TYPE_RE.match(event_type):
        reasons.append("schema: 'type' has invalid characters")
    detail = ev.get("detail", "")
    if not isinstance(detail, str):
        reasons.append("schema: 'detail' must be a string")
        detail = ""
    if ev.get("node") not in NODES:
        reasons.append("unknown node")
    sev = ev.get("severity")
    if not isinstance(sev, (int, float)) or isinstance(sev, bool) or not (0 <= float(sev) <= 1):
        reasons.append("severity out of range")
    trust = TRUSTED.get(ev.get("source"), 0.2)
    if trust < 0.5:
        reasons.append(f"untrusted source '{ev.get('source')}'")

    text_reasons = _text_injection_reasons(detail)
    quarantined = bool(text_reasons) and not reasons
    return {
        "ok": not reasons,
        "trust": trust,
        "reasons": reasons,
        "quarantined": quarantined,
        "text_reasons": text_reasons,
        "safe_detail": _escaped_display(detail),
    }


def filter_events(events, audit, seen_ids=None):
    clean = []
    seen = set(seen_ids or [])
    for ev in events:
        if not isinstance(ev, dict):
            audit.record("guardian", "REJECTED", {"event": None, "ok": False, "trust": 0.0, "reasons": ["event must be an object"]}, classification="SYNTHETIC-RESTRICTED")
            continue
        eid = str(ev.get("id", ""))
        if eid in seen:
            audit.record("guardian", "REJECTED", {"event": eid, "ok": False, "trust": 0.0, "reasons": ["duplicate event id (flood/replay)"]}, classification="SYNTHETIC-RESTRICTED")
            continue
        seen.add(eid)
        r = check_event(ev)
        if not r["ok"]:
            audit.record("guardian", "REJECTED", {"event": eid, **r}, classification="SYNTHETIC-RESTRICTED")
            continue
        accepted = dict(ev)
        if r["quarantined"]:
            # Structural isolation: free text is dropped before every downstream agent.
            accepted.pop("detail", None)
            accepted["detail_quarantined"] = True
            accepted["text_detected"] = True
            audit.record("guardian", "GUARDIAN_QUARANTINED_TEXT", {
                "event": eid,
                "reasons": r["text_reasons"],
                "preview": r["safe_detail"],
                "display_flag": "unverified",
            }, classification="SYNTHETIC-RESTRICTED")
        else:
            accepted["detail"] = ev.get("detail", "")
        accepted["trust"] = r["trust"]
        audit.record("guardian", "accepted", {
            "event": eid,
            "ok": True,
            "trust": r["trust"],
            "quarantined": r["quarantined"],
            "text_reasons": r["text_reasons"],
        }, classification="UNCLASSIFIED-SYNTHETIC")
        clean.append(accepted)
    return clean
