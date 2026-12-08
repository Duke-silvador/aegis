"""Optional live weather feed via Open-Meteo (no API key).
Returns raw events that MUST go through guardian before use.
Offline/cache fallback to synthetic-style weather event."""
from __future__ import annotations

import json
import time
import os
import urllib.request
from pathlib import Path

from ..simdata import NODE_COORDS

CACHE_PATH = Path(os.environ.get("AEGIS_WEATHER_CACHE", ".cache_open_meteo.json"))
CACHE_TTL_SECONDS = 600


def _cache_get(node, cache_path=CACHE_PATH, ttl=CACHE_TTL_SECONDS):
    p = Path(cache_path)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        item = data.get(node)
        if not item:
            return None
        if time.time() - float(item.get("ts", 0)) > ttl:
            return None
        return item.get("event")
    except Exception:
        return None


def _cache_set(node, event, cache_path=CACHE_PATH):
    p = Path(cache_path)
    data = {}
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data[node] = {"ts": time.time(), "event": event}
    p.write_text(json.dumps(data), encoding="utf-8")


def _fetch_json(url, timeout=5):
    req = urllib.request.Request(url, headers={"User-Agent": "AEGIS-LOG-synthetic-demo/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def offline_mode() -> bool:
    return os.environ.get("AEGIS_OFFLINE") == "1"


def weather_event_for_node(node, coords=None, fetcher=None, cache_path=CACHE_PATH, ttl=CACHE_TTL_SECONDS):
    """Fetch current weather and convert to a raw disruption-like event.
    Never bypasses guardian; caller must validate."""
    coords = coords or NODE_COORDS
    if node not in coords:
        return None
    if offline_mode():
        return {
            "id": f"WX-{node}-OFFLINE",
            "source": "weather_api",
            "type": "weather",
            "node": node,
            "severity": 0.2,
            "detail": "AEGIS_OFFLINE=1: synthetic weather event (no outbound network).",
        }
    cached = _cache_get(node, cache_path=cache_path, ttl=ttl)
    if cached:
        return cached
    lat = coords[node]["lat"]
    lon = coords[node]["lon"]
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           f"&current=wind_speed_10m,precipitation,weather_code")
    fetch = fetcher or _fetch_json
    try:
        payload = fetch(url)
        current = payload.get("current", {})
        wind = float(current.get("wind_speed_10m", 0) or 0)
        precip = float(current.get("precipitation", 0) or 0)
        code = int(current.get("weather_code", 0) or 0)
        # simple synthetic severity mapping
        severity = min(1.0, max(0.0, (wind / 60.0) * 0.7 + (precip / 10.0) * 0.3))
        if code >= 95:  # thunderstorm codes
            severity = max(severity, 0.8)
        detail = f"Open-Meteo live weather: wind={wind} precip={precip} code={code} (synthetic severity mapping)"
        event = {
            "id": f"WX-{node}",
            "source": "weather_api",
            "type": "weather",
            "node": node,
            "severity": round(severity, 3),
            "detail": detail,
        }
        _cache_set(node, event, cache_path=cache_path)
        return event
    except Exception:
        # offline fallback to synthetic
        return {
            "id": f"WX-{node}-FALLBACK",
            "source": "weather_api",
            "type": "weather",
            "node": node,
            "severity": 0.2,
            "detail": "Offline fallback synthetic weather event (Open-Meteo unavailable).",
        }
