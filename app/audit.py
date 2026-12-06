# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Tamper-evident audit log (accountability and non-repudiation).

The client's main complaints were "poor auditing" and "security concerns".
This service writes one row to audit.db for every important action: who
did it, their role, what they did, to which record, when, from which
address and whether it succeeded.

Three things make the log trustworthy:
1. It is a separate database, so case code cannot touch it by mistake.
2. Database triggers block UPDATE and DELETE on the table (append-only).
3. Every row stores an HMAC-SHA256 of its own content plus the hash of the
   previous row. If anyone edits or removes a row directly in the file, the
   chain no longer matches and `verify_chain()` reports the first bad row.
   The HMAC key lives outside the database, so a person who can edit the
   file still cannot rebuild a valid chain.

Audit rows never contain case text, notes or passwords. Only IDs, field
names and short labels go into `details` (GDPR data minimisation).
"""

import hashlib
import hmac
import json
import sqlite3

from flask import current_app, has_request_context, request
from flask_login import current_user

from .constants import AUDIT_ACTIONS, OUTCOME_SUCCESS, OUTCOMES
from .db import get_audit_db, transaction
from .utils import now_iso

GENESIS_HASH = "0" * 64

# The columns that are protected by the hash, in a fixed order.
HASHED_FIELDS = (
    "occurred_at", "actor_user_id", "actor_email", "actor_role", "action",
    "target_type", "target_id", "outcome", "ip_address", "details",
)

MAX_DETAIL_VALUE_LENGTH = 200


def _hmac_key():
    return current_app.config["AUDIT_HMAC_KEY"].encode("utf-8")


def _canonical(entry):
    """Serialise the protected fields the same way every time."""
    data = {field: entry.get(field) for field in HASHED_FIELDS}
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


def compute_entry_hash(key, prev_hash, entry):
    """HMAC-SHA256 over the previous hash and this entry's content."""
    message = prev_hash.encode("ascii") + b"|" + _canonical(entry)
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _clean_details(details):
    """Keep only simple values and cut long strings, so nobody can push
    large or sensitive text into the audit log by accident."""
    if not details:
        return None
    cleaned = {}
    for key, value in details.items():
        if value is None or isinstance(value, (bool, int, float)):
            cleaned[str(key)] = value
        else:
            cleaned[str(key)] = str(value)[:MAX_DETAIL_VALUE_LENGTH]
    return json.dumps(cleaned, sort_keys=True, separators=(",", ":"))


def _client_ip():
    if has_request_context():
        return request.remote_addr
    return "cli"


def record_event(action, outcome=OUTCOME_SUCCESS, target_type=None, target_id=None,
                 details=None, actor_id=None, actor_email=None, actor_role=None):
    """Append one audit event.

    If no actor is given, the logged-in user is used. For a failed login
    there is no logged-in user, so the caller passes the attempted email.
    """
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    if outcome not in OUTCOMES:
        raise ValueError(f"Unknown audit outcome: {outcome}")

    if actor_id is None and has_request_context() and current_user.is_authenticated:
        actor_id = current_user.id
        actor_email = actor_email or current_user.email
        actor_role = actor_role or current_user.role

    entry = {
        "occurred_at": now_iso(),
        "actor_user_id": actor_id,
        "actor_email": (actor_email or None) and str(actor_email)[:254],
        "actor_role": actor_role,
        "action": action,
        "target_type": target_type,
        "target_id": None if target_id is None else str(target_id),
        "outcome": outcome,
        "ip_address": _client_ip(),
        "details": _clean_details(details),
    }

    conn = get_audit_db()
    try:
        # BEGIN IMMEDIATE takes the write lock before reading the last hash,
        # so two requests cannot both link to the same previous row.
        with transaction(conn, immediate=True):
            row = conn.execute(
                "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1"
            ).fetchone()
            prev_hash = row["entry_hash"] if row else GENESIS_HASH
            entry_hash = compute_entry_hash(_hmac_key(), prev_hash, entry)
            conn.execute(
                """INSERT INTO audit_log
                   (occurred_at, actor_user_id, actor_email, actor_role, action,
                    target_type, target_id, outcome, ip_address, details,
                    prev_hash, entry_hash)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (entry["occurred_at"], entry["actor_user_id"], entry["actor_email"],
                 entry["actor_role"], entry["action"], entry["target_type"],
                 entry["target_id"], entry["outcome"], entry["ip_address"],
                 entry["details"], prev_hash, entry_hash),
            )
    except sqlite3.Error:
        # Availability over strictness: the user's action has already been
        # saved, so we do not fail the request. Instead we write the event to
        # the application log so the evidence is not lost, and an operator is
        # alerted by the CRITICAL level.
        current_app.logger.critical(
            "AUDIT WRITE FAILED action=%s outcome=%s target=%s:%s actor_id=%s",
            action, outcome, target_type, target_id, actor_id,
        )


def verify_chain():
    """Recalculate every hash in order and report the first problem.

    Returns a dict: ok, checked (rows checked), first_bad_id, reason and
    last_hash. Reads rows one by one, so memory use stays low even for a
    large log.
    """
    conn = get_audit_db()
    key = _hmac_key()
    expected_prev = GENESIS_HASH
    checked = 0
    last_id = 0
    cursor = conn.execute("SELECT * FROM audit_log ORDER BY id ASC")
    for row in cursor:
        entry = {field: row[field] for field in HASHED_FIELDS}
        if row["id"] != last_id + 1:
            return {"ok": False, "checked": checked, "first_bad_id": row["id"],
                    "reason": "A row is missing before this entry.", "last_hash": expected_prev}
        if row["prev_hash"] != expected_prev:
            return {"ok": False, "checked": checked, "first_bad_id": row["id"],
                    "reason": "Link to the previous entry is broken.", "last_hash": expected_prev}
        if not hmac.compare_digest(compute_entry_hash(key, row["prev_hash"], entry), row["entry_hash"]):
            return {"ok": False, "checked": checked, "first_bad_id": row["id"],
                    "reason": "Entry content does not match its hash.", "last_hash": expected_prev}
        expected_prev = row["entry_hash"]
        last_id = row["id"]
        checked += 1
    return {"ok": True, "checked": checked, "first_bad_id": None, "reason": None, "last_hash": expected_prev}


def _like_pattern(text):
    """Escape LIKE wildcards in user input so '%' and '_' are matched literally."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# Fixed queries with optional filters. A filter is switched off by passing
# NULL, so the SQL text never changes and every value is a bound parameter.
_COUNT_EVENTS_SQL = """
    SELECT COUNT(*) FROM audit_log
    WHERE (:action IS NULL OR action = :action)
      AND (:outcome IS NULL OR outcome = :outcome)
      AND (:actor IS NULL OR actor_email LIKE :actor ESCAPE '\\')
"""

_LIST_EVENTS_SQL = """
    SELECT * FROM audit_log
    WHERE (:action IS NULL OR action = :action)
      AND (:outcome IS NULL OR outcome = :outcome)
      AND (:actor IS NULL OR actor_email LIKE :actor ESCAPE '\\')
    ORDER BY id DESC
    LIMIT :limit OFFSET :offset
"""


def list_events(action=None, outcome=None, actor=None, page=1, per_page=50):
    """Return (rows, total) for the audit viewer, newest first."""
    params = {
        "action": action if action in AUDIT_ACTIONS else None,
        "outcome": outcome if outcome in OUTCOMES else None,
        "actor": _like_pattern(actor) if actor else None,
    }
    conn = get_audit_db()
    total = conn.execute(_COUNT_EVENTS_SQL, params).fetchone()[0]
    params.update({"limit": per_page, "offset": max(page - 1, 0) * per_page})
    rows = conn.execute(_LIST_EVENTS_SQL, params).fetchall()
    return rows, total


def recent_events(limit=10):
    return get_audit_db().execute(
        "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()


def count_events(action, outcome=None, since_iso=None):
    """Small helper for dashboard figures (for example failed logins today)."""
    return get_audit_db().execute(
        """SELECT COUNT(*) FROM audit_log
           WHERE action = :action
             AND (:outcome IS NULL OR outcome = :outcome)
             AND (:since IS NULL OR occurred_at >= :since)""",
        {"action": action, "outcome": outcome, "since": since_iso},
    ).fetchone()[0]
