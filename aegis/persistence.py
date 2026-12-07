"""SQLite persistence (stdlib sqlite3). Keeps simdata as seed.
Migrations are versioned SQL scripts in aegis/migrations/."""
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from . import simdata

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
DEFAULT_DB = Path("aegis.db")


def connect(db_path=None):
    path = Path(db_path) if db_path else DEFAULT_DB
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _applied_versions(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    rows = conn.execute("SELECT version FROM schema_version ORDER BY version").fetchall()
    return {int(r["version"]) for r in rows}


def migrate(conn):
    applied = _applied_versions(conn)
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        ver = int(path.name.split("_", 1)[0])
        if ver in applied:
            continue
        sql = path.read_text(encoding="utf-8")
        conn.executescript(sql)
        conn.execute("INSERT OR IGNORE INTO schema_version(version, applied_at) VALUES (?, ?)",
                     (ver, datetime.now(timezone.utc).isoformat()))
        conn.commit()
    return _applied_versions(conn)


def seed_from_simdata(conn):
    # only seed when empty
    cur = conn.execute("SELECT COUNT(*) AS n FROM stock").fetchone()
    if cur["n"] > 0:
        return False
    for niin, whs in simdata.STOCK.items():
        for wh, qty in whs.items():
            conn.execute("INSERT INTO stock(niin,warehouse,qty) VALUES (?,?,?)", (niin, wh, qty))
    for platform, parts in simdata.BOM.items():
        for niin, qty in parts.items():
            conn.execute("INSERT INTO bom(platform,niin,qty_per_platform) VALUES (?,?,?)", (platform, niin, qty))
    for m in simdata.INBOUND_MANIFEST:
        conn.execute("INSERT OR REPLACE INTO manifest(shipment,niin,qty,route_json) VALUES (?,?,?,?)",
                     (m["shipment"], m["niin"], m["qty"], json.dumps(m["route"])))
    conn.commit()
    return True


def load_stock(conn):
    out = {}
    for r in conn.execute("SELECT niin, warehouse, qty FROM stock"):
        out.setdefault(r["niin"], {})[r["warehouse"]] = int(r["qty"])
    return out


def load_bom(conn):
    out = {}
    for r in conn.execute("SELECT platform, niin, qty_per_platform FROM bom"):
        out.setdefault(r["platform"], {})[r["niin"]] = int(r["qty_per_platform"])
    return out


def load_manifest(conn):
    rows = conn.execute("SELECT shipment, niin, qty, route_json FROM manifest").fetchall()
    return [{"shipment": r["shipment"], "niin": r["niin"], "qty": int(r["qty"]), "route": json.loads(r["route_json"])} for r in rows]


def record_approval(conn, shipment, option_label, option, audit_hash=None):
    conn.execute(
        "INSERT INTO approvals(ts,shipment,option_label,option_json,audit_hash) VALUES (?,?,?,?,?)",
        (datetime.now(timezone.utc).isoformat(), shipment, option_label, json.dumps(option, default=str), audit_hash),
    )
    conn.commit()


def record_audit_entries(conn, entries):
    for e in entries:
        conn.execute(
            "INSERT OR IGNORE INTO audit_entries(ts,agent,action,data_json,prev_hash,hash) VALUES (?,?,?,?,?,?)",
            (e["ts"], e["agent"], e["action"], json.dumps(e["data"], default=str), e["prev"], e["hash"]),
        )
    conn.commit()


def init_db(db_path=None):
    conn = connect(db_path)
    migrate(conn)
    seed_from_simdata(conn)
    return conn
