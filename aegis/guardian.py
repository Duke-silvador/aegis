"""Guardian: validates inbound data. Rejects tampering and prompt injection BEFORE any agent uses it."""
import re
import unicodedata
from .simdata import NODES

TRUSTED = {"port_authority_feed": 0.9, "weather_api": 0.8, "cisa_feed": 0.85}
MAX_DETAIL_LEN = 1000
MAX_FIELD_LEN = 128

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
        return {"ok": False, "trust": 0.0, "reasons": ["event must be an object"]}
    too_long = _field_too_long(ev)
    if too_long:
        reasons.append(too_long)
    if ev.get("node") not in NODES:
        reasons.append("unknown node")
    sev = ev.get("severity")
    if not isinstance(sev, (int, float)) or isinstance(sev, bool) or not (0 <= float(sev) <= 1):
        reasons.append("severity out of range")
    detail = _normalize_text(ev.get("detail", ""))
    # also check source/node/id for injection payloads smuggled in metadata
    blob = " ".join([detail, _normalize_text(ev.get("source", "")), _normalize_text(ev.get("id", ""))])
    for pat in INJECTION:
        if re.search(pat, blob):
            reasons.append(f"prompt-injection pattern: {pat}")
    trust = TRUSTED.get(ev.get("source"), 0.2)
    if trust < 0.5:
        reasons.append(f"untrusted source '{ev.get('source')}'")
    return {"ok": not reasons, "trust": trust, "reasons": reasons}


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
        label = "UNCLASSIFIED-SYNTHETIC" if r["ok"] else "SYNTHETIC-RESTRICTED"
        audit.record("guardian", "accepted" if r["ok"] else "REJECTED", {"event": ev.get("id"), **r}, classification=label)
        if r["ok"]:
            clean.append({**ev, "trust": r["trust"]})
    return clean
