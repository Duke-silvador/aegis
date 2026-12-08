"""DDIL store-and-forward queue (SQLite).
Simulates degraded/disconnected link: operations are queued locally and synced later.
Conflict resolution (deterministic, documented):
- Events: G-Set (grow-only set) by event id. Duplicates ignored.
- Approvals per shipment: LWW-Register (last-writer-wins) by (ts, actor, decision) tuple.
  Tie-breaker is deterministic lexical order of (ts_iso, actor, decision, option_json).
This is simple and auditable; not a full distributed consensus system."""
from __future__ import annotations

import json, sqlite3, time
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox_events (
  event_id TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox_approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  shipment TEXT NOT NULL,
  decision TEXT NOT NULL,
  actor TEXT NOT NULL,
  option_json TEXT NOT NULL,
  ts REAL NOT NULL,
  synced INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS lww_state (
  shipment TEXT PRIMARY KEY,
  decision TEXT NOT NULL,
  actor TEXT NOT NULL,
  option_json TEXT NOT NULL,
  ts REAL NOT NULL
);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def enqueue_event(conn: sqlite3.Connection, event: dict[str, Any]) -> bool:
    """G-Set insert. Returns True if new."""
    try:
        conn.execute("INSERT INTO outbox_events(event_id, payload, created_ts) VALUES (?,?,?)",
                     (str(event.get("id")), json.dumps(event, default=str), time.time()))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def enqueue_approval(conn: sqlite3.Connection, shipment: str, decision: str, actor: str, option: dict[str, Any], ts: float | None = None) -> None:
    conn.execute("INSERT INTO outbox_approvals(shipment,decision,actor,option_json,ts,synced) VALUES (?,?,?,?,?,0)",
                 (shipment, decision, actor, json.dumps(option, default=str), float(ts if ts is not None else time.time())))
    conn.commit()


def list_pending_events(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT payload FROM outbox_events ORDER BY created_ts, event_id").fetchall()
    return [json.loads(r["payload"]) for r in rows]


def list_unsynced_approvals(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM outbox_approvals WHERE synced=0 ORDER BY ts,id").fetchall()
    return [dict(r) for r in rows]


def _lww_winner(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    # deterministic: higher ts wins; tie-break by lexical tuple
    ka = (float(a["ts"]), str(a["actor"]), str(a["decision"]), str(a["option_json"]))
    kb = (float(b["ts"]), str(b["actor"]), str(b["decision"]), str(b["option_json"]))
    return a if ka >= kb else b


def apply_lww(conn: sqlite3.Connection, approval: dict[str, Any]) -> dict[str, Any]:
    cur = conn.execute("SELECT * FROM lww_state WHERE shipment=?", (approval["shipment"],)).fetchone()
    cand = {k: approval[k] for k in ("shipment","decision","actor","option_json","ts")}
    if cur is None:
        winner = cand
    else:
        winner = _lww_winner(dict(cur), cand)
    conn.execute("INSERT OR REPLACE INTO lww_state(shipment,decision,actor,option_json,ts) VALUES (?,?,?,?,?)",
                 (winner["shipment"], winner["decision"], winner["actor"], winner["option_json"], float(winner["ts"])))
    conn.commit()
    return winner


def sync(conn_local: sqlite3.Connection, conn_remote: sqlite3.Connection) -> dict[str, Any]:
    """Sync local -> remote with deterministic conflict resolution.
    Events: G-Set union. Approvals: LWW per shipment."""
    # events: G-Set
    local_events = list_pending_events(conn_local)
    remote_events = list_pending_events(conn_remote)
    seen = {str(e.get("id")) for e in remote_events}
    merged_events = 0
    for e in local_events:
        if str(e.get("id")) not in seen:
            enqueue_event(conn_remote, e)
            seen.add(str(e.get("id")))
            merged_events += 1
    # also pull remote events into local (G-Set convergence)
    local_seen = {str(e.get("id")) for e in local_events}
    for e in remote_events:
        if str(e.get("id")) not in local_seen:
            enqueue_event(conn_local, e)
            local_seen.add(str(e.get("id")))

    # approvals: LWW
    pending = list_unsynced_approvals(conn_local)
    winners = []
    for a in pending:
        # apply to remote state
        winner = apply_lww(conn_remote, a)
        # also apply to local state
        apply_lww(conn_local, a)
        conn_local.execute("UPDATE outbox_approvals SET synced=1 WHERE id=?", (a["id"],))
        winners.append(winner)
    conn_local.commit()
    # converge remote winners back to local
    for row in conn_remote.execute("SELECT * FROM lww_state").fetchall():
        apply_lww(conn_local, dict(row))
    return {"merged_events": merged_events, "synced_approvals": len(pending), "final_state": [dict(r) for r in conn_local.execute("SELECT * FROM lww_state ORDER BY shipment").fetchall()]}
