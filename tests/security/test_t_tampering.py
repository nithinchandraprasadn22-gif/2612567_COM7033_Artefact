# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""STRIDE - Tampering. Can someone change data they should not?
(ST-15, ST-16, ST-23, and detection of direct database edits)"""

import sqlite3

import pytest

from app.models import cases as case_repo
from app.security.crypto import DECRYPT_FAILED_TEXT

SQLI_PAYLOADS = ["' OR '1'='1", "' OR 1=1 --", "admin'--", "\"; DROP TABLE users; --",
                 "1; DELETE FROM cases", "%' UNION SELECT password_hash FROM users --"]


@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
def test_st15_sql_injection_in_login_does_not_bypass_auth(app, people, payload):
    """ST-15 (T-04): classic injection strings are just wrong credentials."""
    c = app.test_client()
    response = c.post("/auth/login", data={"email": payload, "password": payload})
    assert response.status_code == 200 and b"Login failed" in response.data
    response = c.post("/auth/login", data={"email": people.admin.email, "password": payload})
    assert b"Login failed" in response.data
    assert c.get("/admin/").status_code == 302
    with app.app_context():
        from app.db import get_identity_db
        assert get_identity_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 5


@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
def test_st16_sql_injection_in_search_filters_is_treated_as_text(app, people, login, make_case, payload):
    """ST-16 (T-04): admin search boxes bind input as data; nothing leaks or breaks."""
    make_case(people.student)
    admin = login(people.admin)
    for url in (f"/admin/cases?q={payload}", f"/admin/users?q={payload}", f"/admin/audit?actor={payload}",
                f"/admin/cases?status={payload}&category={payload}&assigned={payload}"):
        response = admin.get(url)
        assert response.status_code == 200
        assert b"$2b$" not in response.data
    with app.app_context():
        assert case_repo.get_case(1) is not None


def test_st23_owner_cannot_be_forged_when_creating_a_case(app, people, login):
    """ST-23 (T-05): student_user_id in the form is ignored; the session decides."""
    response = login(people.student).post("/student/cases/new", data={
        "category": "Other", "subject": "Forged owner", "description": "Trying to file this for someone else.",
        "consent": "y", "student_user_id": people.other_student.id, "status": "Closed",
        "assigned_staff_id": people.staff.id})
    case_id = int(response.headers["Location"].split("/")[-1])
    with app.app_context():
        case = case_repo.get_case(case_id)
    assert case["student_user_id"] == people.student.id
    assert case["status"] == "New" and case["assigned_staff_id"] is None


def test_st23_students_cannot_use_staff_actions(people, login, make_case):
    """ST-23 (T-05): a student cannot change status or add notes, even on their own case."""
    case_id = make_case(people.student, assign_to=people.staff)
    student = login(people.student)
    assert student.post(f"/cases/{case_id}/status", data={"status": "Closed"}).status_code == 403
    assert student.post(f"/cases/{case_id}/notes", data={"note": "fake note"}).status_code == 403


def test_st23_staff_cannot_change_unassigned_cases(people, login, make_case):
    case_id = make_case(people.student, assign_to=people.other_staff)
    staff = login(people.staff)
    assert staff.post(f"/cases/{case_id}/status", data={"status": "Closed"}).status_code == 403
    assert staff.post(f"/cases/{case_id}/notes", data={"note": "not mine"}).status_code == 403


def test_st23_state_changes_require_post(people, login, make_case):
    case_id = make_case(people.student, assign_to=people.staff)
    admin = login(people.admin)
    for path in (f"/cases/{case_id}/status", f"/cases/{case_id}/notes", f"/admin/cases/{case_id}/archive",
                 f"/admin/users/{people.staff.id}/deactivate", f"/student/cases/{case_id}/reply"):
        assert admin.get(path).status_code == 405


def test_st23_direct_edit_of_encrypted_field_is_detected(app, people, login, make_case, tmp_path):
    """ST-23 (T-06): changing ciphertext in the file is caught by Fernet's HMAC."""
    case_id = make_case(people.student, assign_to=people.staff)
    conn = sqlite3.connect(tmp_path / "cases.db")
    token = conn.execute("SELECT description_enc FROM cases WHERE id = ?", (case_id,)).fetchone()[0]
    tampered = token[:20] + ("B" if token[20] != "B" else "C") + token[21:]
    conn.execute("UPDATE cases SET description_enc = ? WHERE id = ?", (tampered, case_id))
    conn.commit()
    conn.close()
    page = login(people.staff).get(f"/staff/cases/{case_id}")
    assert page.status_code == 200
    assert DECRYPT_FAILED_TEXT.encode() in page.data
