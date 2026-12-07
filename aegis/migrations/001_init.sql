-- 001_init.sql - initial schema for AEGIS-LOG persistence (synthetic data)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stock (
    niin TEXT NOT NULL,
    warehouse TEXT NOT NULL,
    qty INTEGER NOT NULL,
    PRIMARY KEY (niin, warehouse)
);

CREATE TABLE IF NOT EXISTS bom (
    platform TEXT NOT NULL,
    niin TEXT NOT NULL,
    qty_per_platform INTEGER NOT NULL,
    PRIMARY KEY (platform, niin)
);

CREATE TABLE IF NOT EXISTS manifest (
    shipment TEXT PRIMARY KEY,
    niin TEXT NOT NULL,
    qty INTEGER NOT NULL,
    route_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    shipment TEXT NOT NULL,
    option_label TEXT NOT NULL,
    option_json TEXT NOT NULL,
    audit_hash TEXT
);

CREATE TABLE IF NOT EXISTS audit_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    agent TEXT NOT NULL,
    action TEXT NOT NULL,
    data_json TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL UNIQUE
);
