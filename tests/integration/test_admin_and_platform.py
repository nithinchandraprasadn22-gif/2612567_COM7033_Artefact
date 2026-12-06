# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Integration tests for user administration, the audit viewer, CLI tools
and the separate databases (IT-10, IT-11, IT-14, IT-15)."""

import re
import sqlite3
from datetime import timedelta

from cryptography.fernet import Fernet

from app.models import users as user_repo
from app.utils import to_iso, utc_now
from tests.conftest import audit_actions, build_app


def _temp_password(html):
    return re.search(rb'<span class="ref">([^<]+)</span>', html).group(1).decode()


def test_it10_admin_creates_staff_account_with_forced_password_change(app, people, login):
    """IT-10: new account gets a one-time password and must change it at first login."""
    admin = login(people.admin)
    assert admin.get("/admin/users/new").status_code == 200
    page = admin.post("/admin/users/new", data={"full_name": "Sam Lee", "email": "sam@example.ac.uk", "role": "staff"})
    temp = _temp_password(page.data)
    assert len(temp) >= 16
    dup = admin.post("/admin/users/new", data={"full_name": "Sam Lee", "email": "sam@example.ac.uk", "role": "staff"})
    assert b"already exists" in dup.data

    newbie = app.test_client()
    assert newbie.post("/auth/login", data={"email": "sam@example.ac.uk", "password": temp}).status_code == 302
    assert newbie.get("/staff/").headers["Location"].endswith("/account/password")
    newbie.post("/account/password", data={"current_password": temp, "new_password": "silver-garden-kettle-31",
                                           "confirm_password": "silver-garden-kettle-31"})
    assert newbie.get("/staff/").status_code == 200
    assert ("user_created", "success") in audit_actions(app)


def test_it10_admin_creates_student_account(app, people, login):
    admin = login(people.admin)
    missing = admin.post("/admin/users/new", data={"full_name": "New Student", "email": "ns@student.example.ac.uk",
                                                   "role": "student"})
    assert b"Student ID is required" in missing.data
    created = admin.post("/admin/users/new", data={"full_name": "New Student", "email": "ns@student.example.ac.uk",
                                                   "role": "student", "student_number": "2199999",
                                                   "course": "BSc Physics"})
    assert b"Temporary password" in created.data
    with app.app_context():
        assert user_repo.get_by_email("ns@student.example.ac.uk").student_number == "2199999"


def test_it10_role_change_deactivate_unlock_and_reset(app, people, login):
    """IT-10: each account action works, ends sessions where needed and is audited."""
    admin = login(people.admin)
    staff_session = login(people.staff)
    assert admin.get(f"/admin/users/{people.staff.id}").status_code == 200
    assert admin.get("/admin/users?role=staff&q=Kiran").status_code == 200

    admin.post(f"/admin/users/{people.staff.id}/role", data={"role": "admin"})
    with app.app_context():
        assert user_repo.get_by_id(people.staff.id).role == "admin"
    assert staff_session.get("/staff/").status_code == 302     # old session ended
    same = admin.post(f"/admin/users/{people.staff.id}/role", data={"role": "admin"}, follow_redirects=True)
    assert b"already has this role" in same.data
    bad = admin.post(f"/admin/users/{people.staff.id}/role", data={"role": "student"}, follow_redirects=True)
    assert b"choose a valid role" in bad.data

    admin.post(f"/admin/users/{people.other_staff.id}/deactivate")
    assert b"Login failed" in app.test_client().post(
        "/auth/login", data={"email": people.other_staff.email, "password": people.other_staff.password}).data
    again = admin.post(f"/admin/users/{people.other_staff.id}/deactivate", follow_redirects=True)
    assert b"already deactivated" in again.data
    admin.post(f"/admin/users/{people.other_staff.id}/activate")
    assert login(people.other_staff).get("/staff/").status_code == 200
    active = admin.post(f"/admin/users/{people.other_staff.id}/activate", follow_redirects=True)
    assert b"already active" in active.data

    with app.app_context():
        for _ in range(5):
            user_repo.record_failed_login(people.student.id, 5, 15)
        assert user_repo.get_by_id(people.student.id).is_locked()
    assert b"Unlock account" in admin.get(f"/admin/users/{people.student.id}").data
    admin.post(f"/admin/users/{people.student.id}/unlock")
    with app.app_context():
        assert not user_repo.get_by_id(people.student.id).is_locked()

    reset = admin.post(f"/admin/users/{people.student.id}/reset-password")
    temp = _temp_password(reset.data)
    assert app.test_client().post("/auth/login", data={"email": people.student.email,
                                                        "password": temp}).status_code == 302
    own = admin.post(f"/admin/users/{people.admin.id}/reset-password", follow_redirects=True)
    assert b"Change password" in own.data

    actions = {a for a, _ in audit_actions(app)}
    assert {"role_changed", "user_deactivated", "user_activated", "account_unlocked",
            "password_reset_by_admin"} <= actions


def test_it10_deactivating_staff_warns_about_open_cases(people, login, make_case):
    make_case(people.student, assign_to=people.staff)
    page = login(people.admin).post(f"/admin/users/{people.staff.id}/deactivate", follow_redirects=True)
    assert b"1 open case(s)" in page.data


def test_it10_unknown_user_is_404(people, login):
    assert login(people.admin).get("/admin/users/9999").status_code == 404


def test_it11_audit_viewer_filters_and_integrity_check(app, people, login):
    """IT-11: audit page lists, filters, paginates and verifies the chain."""
    app.test_client().post("/auth/login", data={"email": people.student.email, "password": "wrong-password-1"})
    admin = login(people.admin)
    assert b"login failed" in admin.get("/admin/audit?action=login_failed").data
    assert b"No audit events match" in admin.get("/admin/audit?actor=nobody-here").data
    assert admin.get("/admin/audit?outcome=failure&page=abc").status_code == 200
    verified = admin.post("/admin/audit/verify")
    assert b"Integrity check passed" in verified.data
    assert ("audit_verified", "success") in audit_actions(app)
    overview = admin.get("/admin/")
    assert b"Failed logins" in overview.data and b"Recent activity" in overview.data


def test_it11_admin_case_filters(people, login, make_case):
    make_case(people.student, category="Wellbeing", subject="Low mood")
    make_case(people.student, category="Academic", subject="Deadline", assign_to=people.staff)
    admin = login(people.admin)
    wellbeing = admin.get("/admin/cases?category=Wellbeing").data
    assert b"Low mood" in wellbeing and b"Deadline" not in wellbeing
    assigned = admin.get(f"/admin/cases?assigned={people.staff.id}").data
    assert b"Deadline" in assigned and b"Low mood" not in assigned
    unassigned = admin.get("/admin/cases?assigned=unassigned").data
    assert b"Low mood" in unassigned and b"Deadline" not in unassigned
    assert b"No cases match" in admin.get("/admin/cases?q=SSC-1999").data


def test_it14_cli_commands(tmp_path, monkeypatch):
    """IT-14: init-db, seed-demo, verify-audit, rotate-key, purge-archived and create-admin."""
    app = build_app(tmp_path)
    runner = app.test_cli_runner()
    assert "Databases ready" in runner.invoke(args=["init-db"]).output
    seeded = runner.invoke(args=["seed-demo"])
    assert "Demo data loaded" in seeded.output
    assert "already loaded" in runner.invoke(args=["seed-demo"]).output
    assert "Audit log OK" in runner.invoke(args=["verify-audit"]).output

    new_key = Fernet.generate_key().decode()
    app.config["FIELD_ENCRYPTION_KEYS"] = f"{new_key},{app.config['FIELD_ENCRYPTION_KEYS']}"
    from app.security import crypto
    crypto.init_app(app)
    assert "Re-encrypted" in runner.invoke(args=["rotate-key"]).output
    app.config["FIELD_ENCRYPTION_KEYS"] = new_key
    crypto.init_app(app)
    with app.app_context():
        from app.models import cases as case_repo
        assert case_repo.decrypt_case(case_repo.get_case(1))["subject"].startswith("Extension request")

    assert "Removed 0" in runner.invoke(args=["purge-archived", "--yes"]).output
    assert "Removed 1" in runner.invoke(args=["purge-archived", "--days", "0", "--yes"]).output
    assert runner.invoke(args=["purge-archived", "--days", "-1", "--yes"]).exit_code != 0

    weak = runner.invoke(args=["create-admin", "--email", "boss@example.ac.uk", "--name", "Big Boss",
                               "--password", "short"])
    assert weak.exit_code != 0
    ok = runner.invoke(args=["create-admin", "--email", "boss@example.ac.uk", "--name", "Big Boss",
                             "--password", "granite-willow-saffron-64"])
    assert "created" in ok.output
    dup = runner.invoke(args=["create-admin", "--email", "boss@example.ac.uk", "--name", "Big Boss",
                              "--password", "granite-willow-saffron-64"])
    assert dup.exit_code != 0

    conn = sqlite3.connect(app.config["AUDIT_DB_PATH"])
    conn.execute("DROP TRIGGER audit_log_block_delete")
    conn.execute("DELETE FROM audit_log WHERE id = 2")
    conn.commit()
    conn.close()
    broken = runner.invoke(args=["verify-audit"])
    assert broken.exit_code != 0 and "BROKEN at entry 3" in broken.output


def test_it14_seed_demo_refused_in_production(tmp_path):
    app = build_app(tmp_path, "production", SECRET_KEY="s" * 40, AUDIT_HMAC_KEY="h" * 40,
                    FIELD_ENCRYPTION_KEYS=Fernet.generate_key().decode())
    result = app.test_cli_runner().invoke(args=["seed-demo"])
    assert result.exit_code != 0 and "disabled" in result.output


def test_it15_three_separate_databases(app, tmp_path):
    """IT-15: identity, case and audit data live in three different files."""
    def tables(path):
        conn = sqlite3.connect(path)
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        conn.close()
        return names - {"sqlite_sequence"}

    assert tables(tmp_path / "identity.db") == {"users"}
    assert tables(tmp_path / "cases.db") == {"cases", "case_updates", "internal_notes"}
    assert tables(tmp_path / "audit.db") == {"audit_log"}


def test_it15_expired_lock_allows_login_again(app, people):
    with app.app_context():
        from app.db import get_identity_db
        conn = get_identity_db()
        conn.execute("UPDATE users SET locked_until = ? WHERE id = ?",
                     (to_iso(utc_now() - timedelta(minutes=1)), people.student.id))
        conn.commit()
    response = app.test_client().post("/auth/login", data={"email": people.student.email,
                                                            "password": people.student.password})
    assert response.status_code == 302
