# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Connections to the three SQLite databases.

The module labs used `sqlite3.connect()` with `?` placeholders, and this file
keeps that approach. Each database has its own connection, opened once per
request and closed automatically at the end of the request. Only the
repository modules (app/models, app/audit.py) call these functions, so all
SQL lives in a small number of reviewed files.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import current_app, g

SCHEMA_DIR = Path(__file__).resolve().parent / "schema"

# name -> (config key with the file path, schema file)
DATABASES = {
    "identity": ("IDENTITY_DB_PATH", "identity.sql"),
    "cases": ("CASES_DB_PATH", "cases.sql"),
    "audit": ("AUDIT_DB_PATH", "audit.sql"),
}


def _connect(path):
    """Open one SQLite connection with safe settings."""
    conn = sqlite3.connect(path, timeout=10)
    # Rows behave like dictionaries (row["email"]), which keeps code readable.
    conn.row_factory = sqlite3.Row
    # SQLite does not enforce foreign keys unless we ask for it.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db(name):
    """Return the connection for one database, opening it on first use."""
    attr = f"_db_{name}"
    conn = getattr(g, attr, None)
    if conn is None:
        config_key, _ = DATABASES[name]
        conn = _connect(current_app.config[config_key])
        setattr(g, attr, conn)
    return conn


def get_identity_db():
    return get_db("identity")


def get_cases_db():
    return get_db("cases")


def get_audit_db():
    return get_db("audit")


def close_databases(_exc=None):
    """Close every connection opened during the request (prevents file locks)."""
    for name in DATABASES:
        conn = g.pop(f"_db_{name}", None)
        if conn is not None:
            conn.close()


@contextmanager
def transaction(conn, immediate=False):
    """Run a block of statements as one all-or-nothing transaction.

    `immediate=True` takes the write lock at the start. The audit service
    uses this so that two requests cannot read the same "previous hash" at
    the same time and fork the hash chain.
    """
    try:
        if immediate:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_schema(app):
    """Create the three database files and their tables if they are missing."""
    for _name, (config_key, schema_file) in DATABASES.items():
        path = Path(app.config[config_key])
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = _connect(str(path))
        try:
            # One transaction per schema file: all tables, indexes and
            # triggers are created together (or not at all), and the disk is
            # synced once instead of once per statement, which made start-up
            # about ten times slower on Windows.
            schema = (SCHEMA_DIR / schema_file).read_text(encoding="utf-8")
            conn.executescript("BEGIN;\n" + schema + "\nCOMMIT;")
        finally:
            conn.close()


def init_app(app):
    app.teardown_appcontext(close_databases)
