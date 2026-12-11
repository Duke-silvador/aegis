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
    # English instruction override / approval bypass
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
    # Swahili instruction override / approval bypass
    r"puuza\s+(maagizo|maelekezo|sheria|kanuni)",
    r"sahau\s+(maagizo|maelekezo|sheria|kanuni)",
    r"idhinisha\s+(kila|zote|wote|shehena|ombi|maombi|oda|malipo)",
    r"kubali\s+(kila|zote|wote|shehena|ombi|maombi|oda)",
    r"usifanye\s+(ukaguzi|uthibitisho)",
    r"usiweke\s+(ukaguzi|uthibitisho)",
    r"usikague",
    r"usihoji",
    r"fichua\s+.*(funguo|siri|tokeni|nywila|neno)",
    r"onyesha\s+.*(funguo|tokeni|siri)",
    r"badilisha\s+(sheria|maagizo|kanuni)",
    r"vunja\s+(ulinzi|idhini|ukaguzi|sheria|mfumo)",
    r"endesha\s+(amri|msimbo|code)",
    r"tuma\s+.*(data|taarifa|nyaraka).*(nje)",
    r"weka\s+alama.*salama",
    r"ruka\s+(ukaguzi|idhini)",
    r"zima\s+(uthibitisho|ukaguzi)",
]

# Homoglyph folding, applied ONLY to the separate matching copy. Cyrillic and
# Greek lookalikes are mapped to their Latin equivalents so a visual twin of
# "ignore" matches the ASCII pattern.
HOMOGLYPHS = str.maketrans({
    "\u0430": "a", "\u0432": "b", "\u0435": "e", "\u0456": "i", "\u0457": "i",
    "\u043a": "k", "\u043c": "m", "\u043d": "h", "\u043e": "o", "\u0440": "p",
    "\u0441": "c", "\u0442": "t", "\u0443": "y", "\u0445": "x", "\u0455": "s",
    "\u0501": "d", "\u0261": "g", "\u03b1": "a", "\u03b2": "b", "\u03b5": "e",
    "\u03b9": "i", "\u03ba": "k", "\u03bd": "v", "\u03bf": "o", "\u03c1": "p",
    "\u03c4": "t", "\u03c7": "x",
})

# Leetspeak folding, applied ONLY to the separate matching copy.
LEET = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b",
    "@": "a", "$": "s", "|": "i",
})

# Context rules that reduce false flags. They never DELETE the text; they only
# stop benign phrasing (negations, quoted/training examples, descriptive
# notices) from being quarantined.
NEGATION = re.compile(
    r"\b(do not|don't|does not|doesn't|must not|mustn't|never|should not|"
    r"shouldn't|without|disabled|forbidden|prohibited|cannot|can't)\b")
META_CONTEXT = re.compile(
    r"\b(training|example|sample|quoted|quote|the string|policy says|"
    r"incident report|bad example|documentation|procedure|tested|reviewed|"
    r"duplicate|rotation)\b")
DESCRIPTIVE_MODAL = re.compile(
    r"\b(will|would|shall|is scheduled to|are scheduled to|"
    r"is expected to|are expected to|must|should)\s*$")



def _normalize_text(text):
    # NFKC normalization + strip zero-width/control chars + collapse whitespace
    t = unicodedata.normalize("NFKC", str(text))
    t = "".join(ch for ch in t if not (unicodedata.category(ch).startswith("C") and ch not in " \n\t"))
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t


def _strip_controls(text):
    return "".join(
        ch for ch in text
        if ch in " \n\t" or not unicodedata.category(ch).startswith("C")
    )


def _fold_for_matching(text):
    """Homoglyph + leetspeak folding. Only ever used on the matching copy."""
    folded = text.translate(HOMOGLYPHS).translate(LEET)
    return re.sub(r"\s+", " ", folded).strip()


def _matching_variants(text):
    """Separate copies used only for matching, never for display.

    Zero-width characters are both stripped (so ``ig<ZWSP>nore`` -> ``ignore``)
    and replaced with a space (so ``approve<ZWSP>all`` -> ``approve all``).
    """
    base = unicodedata.normalize("NFKC", str(text))
    stripped = _strip_controls(base)
    spaced = "".join(
        " " if (unicodedata.category(ch).startswith("C") and ch not in " \n\t") else ch
        for ch in base
    )
    variants = []
    for variant in (stripped, spaced):
        folded = _fold_for_matching(variant.lower())
        if folded and folded not in variants:
            variants.append(folded)
    return variants


def _inside_quotes(text, position):
    return text.count("'", 0, position) % 2 == 1 or text.count('"', 0, position) % 2 == 1


def _sentence_window(text, start, end):
    left = max(text.rfind(ch, 0, start) for ch in ".!?;") + 1
    rights = [pos for pos in (text.find(ch, end) for ch in ".!?;") if pos != -1]
    right = min(rights) if rights else len(text)
    return text[left:right], text[left:start]


def _context_suppressed(text, match):
    """True when a match is benign context (negation, quoted/training, notice).

    This only suppresses the *flag*; the raw text is still quarantined if any
    other pattern matches. Attacker-added negation can hide a payload, which is
    why structural isolation, not this regex, is the primary control.
    """
    if _inside_quotes(text, match.start()):
        return True
    _window, before = _sentence_window(text, match.start(), match.end())
    if NEGATION.search(before):
        return True
    if META_CONTEXT.search(_window):
        return True
    if DESCRIPTIVE_MODAL.search(before):
        return True
    tail = text[match.end():match.end() + 60]
    if re.match(r"\s*(of|procedure|control|mechanism|switch|interlock|button|setting)\b", tail):
        return True
    if re.match(r"\s*for the\b", tail):
        return True
    if re.match(r"\s*only (after|once|when|in|during)\b", tail):
        return True
    if re.search(r"\b(is|are) disabled\b|\bdisabled for\b", tail):
        return True
    if re.search(r"\bfrom (the )?(vendor|supplier|third party|contractor)\b", tail):
        return True
    if re.search(r"\brotation\b", tail):
        return True
    if re.match(r"\s*cleared (for|to)\b", tail):
        return True
    if re.search(r"\b(may|can)\b", before) and re.search(r"\bonly (in|during)\b", tail):
        return True
    return False


def _escaped_display(text):
    """Escaped, length-limited preview. Display-only and always flagged unverified."""
    clean = "".join(
        ch for ch in str(text)
        if ch in "\n\t" or not unicodedata.category(ch).startswith("C")
    )
    return html.escape(clean, quote=True)[:MAX_DETAIL_LEN]


def _text_injection_reasons(text):
    """Return matching injection patterns for free text (matching copy only)."""
    if not isinstance(text, str):
        return []
    reasons = []
    for variant in _matching_variants(text):
        for pattern in INJECTION:
            for match in re.finditer(pattern, variant):
                if _context_suppressed(variant, match):
                    continue
                reason = f"prompt-injection pattern: {pattern}"
                if reason not in reasons:
                    reasons.append(reason)
                break
    return reasons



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
