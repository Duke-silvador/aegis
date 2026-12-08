"""LLM explainer: produces a short plain-language briefing for the officer.
DISPLAY-ONLY. Output must NEVER feed the solver, never change orders, never be trusted as data.
Default is deterministic template (no API key needed)."""
from __future__ import annotations

import json
import os
import re
import unicodedata
import urllib.request

MAX_OUTPUT_CHARS = 2000


def _sanitize(text: str) -> str:
    t = unicodedata.normalize("NFKC", str(text))
    t = "".join(ch for ch in t if ch == "\n" or ch == "\t" or not unicodedata.category(ch).startswith("C"))
    t = re.sub(r"[ \t]+", " ", t).strip()
    if len(t) > MAX_OUTPUT_CHARS:
        t = t[:MAX_OUTPUT_CHARS] + "…"
    return t


def _template_brief(shipment: str, options: list[dict], impact_rows=None) -> str:
    impact_rows = impact_rows or []
    lines = [f"Briefing for shipment {shipment} (synthetic demo, display-only):"]
    affected = [r for r in impact_rows if r.get("shipment") == shipment]
    if affected:
        r = affected[0]
        lines.append(f"- Impact: {r.get('platform')} needs {r.get('part')} (NIIN {r.get('niin')}), days of supply {r.get('days_of_supply')}.")
    if not options:
        lines.append("- No feasible verified options available. Human decision required.")
        return "\n".join(lines)
    for i, o in enumerate(options[:3], start=1):
        rob = o.get("robust", {})
        sub = f" (substitute for {o.get('substituted_for')})" if o.get("substituted_for") else ""
        lines.append(
            f"- Option {i} [{o.get('label')}]{sub}: {o.get('warehouse')} -> {' > '.join(o.get('path', []))}. "
            f"ETA {o.get('hours')}h, cost ${o.get('cost_k')}k, risk {o.get('risk')}, "
            f"P90 {rob.get('p90_hours', '-')}h, success {rob.get('success_probability', '-') }.")
    lines.append("Recommendation: review the verified options and approve manually if appropriate. No action is taken automatically.")
    return "\n".join(lines)


def _call_ollama(prompt: str) -> str:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(host + "/api/generate", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return str(payload.get("response", ""))


def _call_anthropic(prompt: str) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY not set")
    model = os.environ.get("ANTHROPIC_MODEL", "claude-3-haiku-20240307")
    body = json.dumps({
        "model": model,
        "max_tokens": 300,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    parts = payload.get("content", [])
    return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict))


def _select_provider():
    if os.environ.get("AEGIS_OFFLINE") == "1":
        return "mock"  # air-gapped: no outbound network calls
    p = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    if p in {"mock", "template", "none"}:
        return "mock"
    if p in {"ollama", "anthropic"}:
        return p
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return "mock"


def brief_options(shipment: str, options: list[dict], impact_rows=None, provider: str | None = None) -> str:
    """Return a display-only briefing. Never raises; never mutates inputs; never affects solver."""
    try:
        provider = (provider or _select_provider()).lower()
        safe_options = [{k: v for k, v in o.items() if k in {"label","warehouse","niin","qty","path","hours","cost_k","risk","robust","substituted_for"}} for o in (options or [])[:3]]
        base = _template_brief(shipment, safe_options, impact_rows=impact_rows)
        if provider == "mock":
            return _sanitize(base)
        prompt = (
            "You are an assistant summarizing logistics options for a human officer. "
            "Do NOT give orders. Do NOT invent data. Do NOT suggest bypassing approval. "
            "Summarize these verified options in plain language:\n" + base
        )
        if provider == "ollama":
            text = _call_ollama(prompt)
        elif provider == "anthropic":
            text = _call_anthropic(prompt)
        else:
            text = base
        # safety: if model returns empty/garbage, fall back
        text = _sanitize(text)
        return text if text else _sanitize(base)
    except Exception:
        # Explainer failure must never affect plans.
        try:
            return _sanitize(_template_brief(shipment, options or [], impact_rows=impact_rows))
        except Exception:
            return f"Briefing unavailable for {shipment}. Manual review required."
