# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""STRIDE - Repudiation. Can someone deny what they did, or hide it?
(ST-20 and the audit coverage of every important action)"""

import sqlite3

import pytest

from app.audit import verify_chain
from app.db import get_audit_db
from tests.conftest import PASSWORD


def test_st20_every_important_action_is_recorded_with_who_what_when(app, people, login, make_case):
    """ST-20 (T-07): the actions named in the brief all appear in the audit log
    with actor, role, time, IP address and outcome."""
    anon = app.test_client()
    anon.post("/auth/login", data={"email": people.student.email, "password": "wrong-password-xx"})
    for _ in range(5):
        anon.post("/auth/login", data={"email": people.other_student.email, "password": "wrong-password-xx"})
    student = login(people.student)
    created = student.post("/student/cases/new", data={"category": "Academic", "subject": "Audit me please",
                                                       "description": "Checking that actions are logged.",
                                                       "consent": "y"})
    case_id = int(created.headers["Location"].split("/")[-1])
    student.get(f"/student/cases/{case_id}")
    student.get("/student/cases/9999")                                  # denied
    admin = login(people.admin)
    admin.post(f"/admin/cases/{case_id}/assign", data={"staff_id": people.staff.id})
    staff = login(people.staff)
    staff.post(f"/cases/{case_id}/notes", data={"note": "checked"})
    staff.post(f"/cases/{case_id}/status", data={"status": "Closed"})
    admin.post(f"/admin/cases/{case_id}/archive")
    admin.post(f"/admin/users/{people.other_staff.id}/role", data={"role": "admin"})
    student.post("/auth/logout")

    with app.app_context():
        rows = get_audit_db().execute("SELECT * FROM audit_log ORDER BY id").fetchall()
    actions = {r["action"] for r in rows}
    required = {"login_success", "login_failed", "account_locked", "logout", "case_created", "case_viewed",
                "case_assigned", "internal_note_added", "case_status_changed", "case_archived",
                "role_changed", "access_denied"}
    assert required <= actions, f"missing: {required - actions}"
    for row in rows:
        assert row["occurred_at"] and row["action"] and row["outcome"] and row["ip_address"]
        assert row["entry_hash"] and row["prev_hash"]
        if row["action"] in ("case_created", "case_assigned", "role_changed", "case_archived"):
            assert row["actor_user_id"] and row["actor_role"] and row["target_id"]


def test_st20_audit_log_cannot_be_changed_through_the_app_connection(app):
    """ST-20 (T-08): database triggers make the table append-only."""
    with app.test_request_context("/"):
        from app.audit import record_event
        record_event("register", target_type="user", target_id=1)
        conn = get_audit_db()
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("UPDATE audit_log SET outcome = 'failure' WHERE id = 1")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            conn.execute("DELETE FROM audit_log WHERE id = 1")


@pytest.mark.parametrize("attack", ["edit", "delete", "relink"])
def test_st20_direct_file_tampering_is_detected(app, people, login, tmp_path, attack):
    """ST-20 (T-06/T-08): even with the triggers removed, editing, deleting or
    re-linking a row breaks the HMAC chain and the check names the entry."""
    for _ in range(3):
        login(people.student).post("/auth/logout")
    conn = sqlite3.connect(tmp_path / "audit.db")
    conn.execute("DROP TRIGGER audit_log_block_update")
    conn.execute("DROP TRIGGER audit_log_block_delete")
    if attack == "edit":
        conn.execute("UPDATE audit_log SET actor_email = 'someone-else@example.ac.uk' WHERE id = 2")
    elif attack == "delete":
        conn.execute("DELETE FROM audit_log WHERE id = 2")
    else:  # attacker recomputes a plain SHA-256 but does not have the HMAC key
        import hashlib
        conn.execute("UPDATE audit_log SET outcome = 'failure', entry_hash = ? WHERE id = 2",
                     (hashlib.sha256(b"forged").hexdigest(),))
    conn.commit()
    conn.close()
    with app.app_context():
        result = verify_chain()
    assert result["ok"] is False
    assert result["first_bad_id"] in (2, 3)
    page = login(people.admin).post("/admin/audit/verify")
    assert b"Integrity check FAILED" in page.data


def test_st20_audit_never_contains_passwords_or_case_text(app, people, login):
    """ST-20 (T-14): the log is evidence, not a copy of sensitive data."""
    app.test_client().post("/auth/login", data={"email": people.student.email, "password": "MySecretGuess-77"})
    login(people.student).post("/student/cases/new", data={"category": "Wellbeing", "subject": "Private subject",
                                                            "description": "Very private wellbeing details here.",
                                                            "consent": "y"})
    with app.app_context():
        dump = str([tuple(r) for r in get_audit_db().execute("SELECT * FROM audit_log")])
    assert "MySecretGuess" not in dump and PASSWORD not in dump
    assert "Private subject" not in dump and "wellbeing details" not in dump
