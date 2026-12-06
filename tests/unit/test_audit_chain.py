# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for the tamper-evident audit service (UT-06)."""

import json

import pytest

from app import audit
from app.audit import GENESIS_HASH, compute_entry_hash, record_event, verify_chain
from app.db import get_audit_db


def test_ut06_hash_is_deterministic_and_keyed():
    """UT-06: same input and key give the same hash; another key gives another hash."""
    entry = {"occurred_at": "2026-12-06T10:00:00+00:00", "action": "login_success", "outcome": "success"}
    first = compute_entry_hash(b"k" * 32, GENESIS_HASH, entry)
    assert first == compute_entry_hash(b"k" * 32, GENESIS_HASH, entry)
    assert first != compute_entry_hash(b"x" * 32, GENESIS_HASH, entry)
    assert first != compute_entry_hash(b"k" * 32, "1" * 64, entry)
    assert len(first) == 64


def test_ut06_chain_links_and_verifies(app):
    """UT-06: each entry points at the previous hash and the chain verifies."""
    with app.test_request_context("/"):
        record_event("register", target_type="user", target_id=1)
        record_event("login_failed", outcome="failure", actor_email="someone@example.ac.uk")
        rows = get_audit_db().execute("SELECT * FROM audit_log ORDER BY id").fetchall()
        assert rows[0]["prev_hash"] == GENESIS_HASH
        assert rows[1]["prev_hash"] == rows[0]["entry_hash"]
        result = verify_chain()
    assert result["ok"] and result["checked"] == 2


def test_ut06_empty_log_is_valid(app):
    with app.app_context():
        assert verify_chain() == {"ok": True, "checked": 0, "first_bad_id": None,
                                  "reason": None, "last_hash": GENESIS_HASH}


def test_ut06_details_are_cleaned(app):
    """UT-06: long or complex values are cut to short text (no data dumps in logs)."""
    with app.test_request_context("/"):
        record_event("data_export", details={"long": "x" * 500, "obj": {"a": 1}, "n": 3, "flag": True})
        details = json.loads(get_audit_db().execute("SELECT details FROM audit_log").fetchone()[0])
    assert len(details["long"]) == audit.MAX_DETAIL_VALUE_LENGTH
    assert details["obj"] == "{'a': 1}"
    assert details["n"] == 3 and details["flag"] is True


def test_ut06_unknown_action_or_outcome_rejected(app):
    with app.test_request_context("/"):
        with pytest.raises(ValueError):
            record_event("made_up_action")
        with pytest.raises(ValueError):
            record_event("register", outcome="maybe")


def test_ut06_outside_request_marks_source_as_cli(app):
    with app.app_context():
        record_event("encryption_key_rotated", actor_email="cli")
        row = get_audit_db().execute("SELECT ip_address, actor_email FROM audit_log").fetchone()
    assert row["ip_address"] == "cli" and row["actor_email"] == "cli"


def test_ut06_list_and_count_events(app):
    with app.test_request_context("/"):
        for _ in range(3):
            record_event("login_failed", outcome="failure", actor_email="a_b@example.ac.uk")
        record_event("login_success", actor_email="axb@example.ac.uk")
        rows, total = audit.list_events(action="login_failed")
        assert total == 3 and len(rows) == 3
        # LIKE wildcards typed into the filter are matched literally:
        # "_" must not match the "x" in axb, and "%" must not match everything.
        _, literal = audit.list_events(actor="a_b")
        _, none = audit.list_events(actor="%")
        assert literal == 3 and none == 0
        assert audit.count_events("login_failed", "failure") == 3
        assert len(audit.recent_events(2)) == 2
        # Unknown filter values are ignored rather than used.
        _, everything = audit.list_events(action="DROP TABLE", outcome="nope")
        assert everything == 4
