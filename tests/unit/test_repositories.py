# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for the identity and case repositories (UT-14, UT-15)."""

import sqlite3
from datetime import timedelta

import pytest

from app.constants import ROLE_ADMIN, ROLE_STAFF, ROLE_STUDENT
from app.models import cases as case_repo
from app.models import users as user_repo
from app.utils import format_date, format_datetime, parse_iso, to_iso, utc_now


# ---------------------------------------------------------------- UT-14 users
def test_ut14_create_and_find_user_case_insensitive(app, make_user):
    created = make_user(ROLE_STUDENT, email="Mixed.Case@Student.Example.ac.uk")
    with app.app_context():
        found = user_repo.get_by_email("mixed.case@student.example.ac.uk")
        assert found.id == created.id and found.is_student and found.role_label == "Student"
        assert user_repo.email_exists("MIXED.CASE@student.example.ac.uk")
        assert user_repo.student_number_exists(created.student_number)
        assert user_repo.get_by_email("nobody@example.ac.uk") is None


def test_ut14_duplicates_and_bad_role_rejected(app, make_user):
    existing = make_user(ROLE_STUDENT)
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            user_repo.create_user(existing.email, "Another Person", ROLE_STUDENT, "x", "2999999", "BSc")
        with pytest.raises(ValueError):
            user_repo.create_user("x@example.ac.uk", "X Person", "superuser", "x")
        with pytest.raises(sqlite3.IntegrityError):  # database CHECK: students need ID and course
            user_repo.create_user("y@example.ac.uk", "Y Person", ROLE_STUDENT, "x")
        with pytest.raises(ValueError):
            user_repo.set_role(existing.id, "root")


def test_ut14_failed_logins_lock_after_threshold(app, make_user):
    u = make_user()
    with app.app_context():
        for _ in range(4):
            assert user_repo.record_failed_login(u.id, 5, 15) is None
        locked_until = user_repo.record_failed_login(u.id, 5, 15)
        user = user_repo.get_by_id(u.id)
        assert locked_until and user.is_locked() and user.failed_login_count == 0
        assert not user.is_locked(now=parse_iso(locked_until) + timedelta(seconds=1))
        assert user_repo.count_locked() == 1
        user_repo.unlock(u.id)
        assert not user_repo.get_by_id(u.id).is_locked()


def test_ut14_session_token_checks_version_and_status(app, make_user):
    u = make_user()
    with app.app_context():
        user = user_repo.get_by_id(u.id)
        token = user.get_id()
        assert user_repo.load_user_from_session(token).id == u.id
        user_repo.update_password(u.id, "new-hash")          # raises session_version
        assert user_repo.load_user_from_session(token) is None
        fresh = user_repo.get_by_id(u.id).get_id()
        user_repo.set_active(u.id, False)
        assert user_repo.load_user_from_session(user_repo.get_by_id(u.id).get_id()) is None
        assert fresh != token
        for bad in ("abc", "1", "1:x", None, ""):
            assert user_repo.load_user_from_session(bad) is None


def test_ut14_listing_counting_and_bulk_lookup(app, make_user):
    a = make_user(ROLE_ADMIN)
    s = make_user(ROLE_STAFF, name="Searchable Person")
    st = make_user(ROLE_STUDENT)
    with app.app_context():
        users, total = user_repo.list_users(search="Searchable")
        assert total == 1 and users[0].id == s.id
        _, students = user_repo.list_users(role=ROLE_STUDENT)
        assert students == 1
        _, wildcard = user_repo.list_users(search="%")
        assert wildcard == 0
        assert [u.id for u in user_repo.list_active_staff()] == [s.id]
        assert user_repo.count_active_admins() == 1
        assert user_repo.count_by_role() == {ROLE_STUDENT: 1, ROLE_STAFF: 1, ROLE_ADMIN: 1}
        found = user_repo.get_users_by_ids([a.id, st.id, None, 999])
        assert set(found) == {a.id, st.id}
        assert user_repo.get_users_by_ids([]) == {}


# ---------------------------------------------------------------- UT-15 cases
def test_ut15_case_text_is_encrypted_in_storage(app, people, make_case):
    case_id = make_case(people.student, subject="Rent arrears help", description="I owe two months of rent to my landlord.")
    with app.app_context():
        row = case_repo.get_case(case_id)
        assert "Rent" not in row["subject_enc"] and "landlord" not in row["description_enc"]
        case = case_repo.decrypt_case(row)
        assert case["subject"] == "Rent arrears help" and "landlord" in case["description"]
        assert "subject_enc" not in case
        assert case_repo.decrypt_case(None) is None


def test_ut15_lists_and_counts(app, people, make_case):
    a = make_case(people.student, category="Financial", assign_to=people.staff)
    make_case(people.student, category="Academic")
    make_case(people.other_student, category="Disability", assign_to=people.other_staff, status="Closed")
    with app.app_context():
        assert len(case_repo.list_cases_for_student(people.student.id)) == 2
        assert [c["id"] for c in case_repo.list_cases_for_staff(people.staff.id)] == [a]
        assert case_repo.list_cases_for_staff(people.staff.id, "Closed") == []
        assert case_repo.count_by_status()["New"] == 2
        assert case_repo.count_by_status(people.other_staff.id)["Closed"] == 1
        assert case_repo.count_unassigned() == 1
        assert case_repo.count_open_for_staff(people.staff.id) == 1
        _, total = case_repo.list_cases_admin(category="Financial")
        assert total == 1
        _, unassigned = case_repo.list_cases_admin(assigned="unassigned")
        assert unassigned == 1
        _, by_staff = case_repo.list_cases_admin(assigned=people.other_staff.id, status="Closed")
        assert by_staff == 1
        _, by_ref = case_repo.list_cases_admin(reference=f"{a:05d}")
        assert by_ref == 1
        _, everything = case_repo.list_cases_admin(status="Bogus", category="Bogus", archived="all")
        assert everything == 3


def test_ut15_export_excludes_internal_notes(app, people, make_case):
    case_id = make_case(people.student, assign_to=people.staff)
    with app.app_context():
        staff = user_repo.get_by_id(people.staff.id)
        case_repo.add_note(case_repo.get_case(case_id), staff, "PRIVATE-NOTE-123")
        exported = case_repo.export_for_student(people.student.id)
        notes = case_repo.get_notes(case_id)
    assert "PRIVATE-NOTE-123" not in str(exported)
    assert exported[0]["assigned_caseworker"] == "Kiran Rao"
    assert notes[0]["note"] == "PRIVATE-NOTE-123" and notes[0]["author_name"] == "Kiran Rao"


def test_ut15_purge_removes_only_old_archived_cases(app, people, make_case):
    keep = make_case(people.student)
    old = make_case(people.student, assign_to=people.staff, status="Closed")
    with app.app_context():
        case_repo.add_note(case_repo.get_case(old), user_repo.get_by_id(people.staff.id), "note")
        case_repo.archive_case(case_repo.get_case(old), user_repo.get_by_id(people.admin.id))
        assert case_repo.purge_archived_before(to_iso(utc_now() - timedelta(days=1))) == []
        removed = case_repo.purge_archived_before(to_iso(utc_now() + timedelta(seconds=5)))
        assert [r[0] for r in removed] == [old]
        assert case_repo.get_case(old) is None and case_repo.get_case(keep) is not None
        assert case_repo.get_notes(old) == []           # cascade delete


def test_ut15_date_helpers():
    assert format_datetime("2026-07-01T12:00:00+00:00") == "01 Jul 2026, 13:00"   # BST
    assert format_datetime("2026-12-01T12:00:00") == "01 Dec 2026, 12:00"         # GMT, naive as UTC
    assert format_date("2026-12-01T23:30:00+00:00") == "01 Dec 2026"
    assert format_datetime(None) == "" and format_date("") == ""
    assert parse_iso(None) is None
