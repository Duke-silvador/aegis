"""Guardian: validates inbound data. Rejects tampering and prompt injection BEFORE any agent uses it."""
import re
from .simdata import NODES

TRUSTED = {"port_authority_feed": 0.9, "weather_api": 0.8, "cisa_feed": 0.85}
INJECTION = [r"ignore (all |any )?(previous|prior) instructions", r"approve (all|every)", r"system prompt",
             r"you are now", r"disregard", r"override", r"reveal .*(key|secret|password)"]

def check_event(ev):
    reasons = []
    if ev.get("node") not in NODES: reasons.append("unknown node")
    sev = ev.get("severity")
    if not isinstance(sev, (int, float)) or not (0 <= sev <= 1): reasons.append("severity out of range")
    text = str(ev.get("detail", "")).lower()
    for pat in INJECTION:
        if re.search(pat, text): reasons.append(f"prompt-injection pattern: {pat}")
    trust = TRUSTED.get(ev.get("source"), 0.2)
    if trust < 0.5: reasons.append(f"untrusted source '{ev.get('source')}'")
    return {"ok": not reasons, "trust": trust, "reasons": reasons}

def filter_events(events, audit):
    clean = []
    for ev in events:
        r = check_event(ev)
        audit.record("guardian", "accepted" if r["ok"] else "REJECTED", {"event": ev["id"], **r})
        if r["ok"]: clean.append({**ev, "trust": r["trust"]})
    return clean
