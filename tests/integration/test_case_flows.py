# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Integration tests for the student, staff and admin case workflows
(IT-03 to IT-09, IT-13)."""

import json

from app.models import cases as case_repo
from tests.conftest import audit_actions

NEW_CASE = {
    "category": "Financial",
    "subject": "Hardship fund question",
    "description": "My shift hours were cut and I cannot pay this month's rent.",
    "consent": "y",
}


def test_it03_student_submits_request(app, people, login):
    """IT-03: request stored encrypted, owner from session, listed on dashboard, audited without text."""
    c = login(people.student)
    assert c.get("/student/cases/new").status_code == 200
    response = c.post("/student/cases/new", data=dict(NEW_CASE, student_user_id=people.other_student.id))
    assert response.status_code == 302
    case_id = int(response.headers["Location"].rstrip("/").split("/")[-1])
    with app.app_context():
        case = case_repo.get_case(case_id)
    assert case["student_user_id"] == people.student.id   # extra form field ignored
    assert case["status"] == "New" and case["category"] == "Financial"
    page = c.get("/student/")
    assert b"Hardship fund question" in page.data and case["reference"].encode() in page.data
    with app.app_context():
        from app.db import get_audit_db
        details = get_audit_db().execute(
            "SELECT details FROM audit_log WHERE action = 'case_created'").fetchone()[0]
    assert "rent" not in details and "Financial" in details


def test_it03_invalid_request_shows_errors(people, login):
    c = login(people.student)
    response = c.post("/student/cases/new", data={"category": "", "subject": "Hi", "description": "short"})
    assert response.status_code == 200
    assert b"Choose the category" in response.data and b"consent" in response.data


def test_it04_student_views_own_case_and_view_is_audited(app, people, login, make_case):
    """IT-04: owner can open the case; a case_viewed event is written."""
    case_id = make_case(people.student, assign_to=people.staff)
    page = login(people.student).get(f"/student/cases/{case_id}")
    assert page.status_code == 200 and b"Kiran Rao" in page.data and b"family emergency" in page.data
    assert ("case_viewed", "success") in audit_actions(app)


def test_it05_student_reply_moves_awaiting_case_back_to_in_progress(app, people, login, make_case):
    """IT-05: reply on Awaiting Student sets In Progress; closed cases refuse replies."""
    awaiting = make_case(people.student, assign_to=people.staff, status="Awaiting Student")
    closed = make_case(people.student, assign_to=people.staff, status="Closed")
    c = login(people.student)
    assert b"waiting for information from you" in c.get(f"/student/cases/{awaiting}").data
    c.post(f"/student/cases/{awaiting}/reply", data={"message": "Here is my tenancy agreement number."})
    with app.app_context():
        assert case_repo.get_case(awaiting)["status"] == "In Progress"
    refused = c.post(f"/student/cases/{closed}/reply", data={"message": "Please reopen"}, follow_redirects=True)
    assert b"This case is closed" in refused.data
    empty = c.post(f"/student/cases/{awaiting}/reply", data={"message": ""}, follow_redirects=True)
    assert b"Write a message" in empty.data
    assert ("case_message_added", "success") in audit_actions(app)


def test_it06_admin_assigns_case_and_staff_sees_it(app, people, login, make_case):
    """IT-06: assignment by admin appears on the caseworker dashboard and is audited."""
    case_id = make_case(people.student)
    admin = login(people.admin)
    assert b"Choose a caseworker" in admin.get(f"/admin/cases/{case_id}").data
    none_chosen = admin.post(f"/admin/cases/{case_id}/assign", data={"staff_id": 0}, follow_redirects=True)
    assert b"choose an active caseworker" in none_chosen.data
    done = admin.post(f"/admin/cases/{case_id}/assign", data={"staff_id": people.staff.id}, follow_redirects=True)
    assert b"now assigned to Kiran Rao" in done.data
    again = admin.post(f"/admin/cases/{case_id}/assign", data={"staff_id": people.staff.id}, follow_redirects=True)
    assert b"already assigned" in again.data
    assert b"Hardship" not in login(people.staff).get("/staff/").data
    assert b"Coursework extension" in login(people.staff).get("/staff/").data
    assert ("case_assigned", "success") in audit_actions(app)


def test_it07_staff_status_update_reaches_student(app, people, login, make_case):
    """IT-07: status change with a message is visible to the student and audited."""
    case_id = make_case(people.student, assign_to=people.staff)
    staff = login(people.staff)
    staff.post(f"/cases/{case_id}/status", data={"status": "Awaiting Student",
                                                  "message": "Please send your medical note."})
    student_page = login(people.student).get(f"/student/cases/{case_id}")
    assert b"Awaiting Student" in student_page.data and b"Please send your medical note." in student_page.data
    msg_only = staff.post(f"/cases/{case_id}/status", data={"status": "Awaiting Student", "message": "Reminder"},
                          follow_redirects=True)
    assert b"message has been added" in msg_only.data
    bad = staff.post(f"/cases/{case_id}/status", data={"status": "New"}, follow_redirects=True)
    assert b"cannot move from Awaiting Student to New" in bad.data
    invalid = staff.post(f"/cases/{case_id}/status", data={"status": "Approved"}, follow_redirects=True)
    assert b"Not a valid choice" in invalid.data
    actions = audit_actions(app)
    assert ("case_status_changed", "success") in actions and ("case_message_added", "success") in actions


def test_it08_internal_note_visible_to_staff_and_admin(app, people, login, make_case):
    """IT-08: note is saved encrypted, shown to staff and admin, audited without its text."""
    case_id = make_case(people.student, assign_to=people.staff)
    staff = login(people.staff)
    staff.post(f"/cases/{case_id}/notes", data={"note": "Discussed with finance team"})
    assert b"Discussed with finance team" in staff.get(f"/staff/cases/{case_id}").data
    assert b"Discussed with finance team" in login(people.admin).get(f"/admin/cases/{case_id}").data
    empty = staff.post(f"/cases/{case_id}/notes", data={"note": ""}, follow_redirects=True)
    assert b"Internal note" in empty.data
    with app.app_context():
        from app.db import get_audit_db, get_cases_db
        assert "finance" not in str([tuple(r) for r in get_audit_db().execute("SELECT * FROM audit_log")])
        assert "finance" not in get_cases_db().execute("SELECT note_enc FROM internal_notes").fetchone()[0]


def test_it09_archive_closed_case(app, people, login, make_case):
    """IT-09: only closed cases archive; archived cases are read-only and filtered."""
    open_case = make_case(people.student, assign_to=people.staff)
    closed_case = make_case(people.student, assign_to=people.staff, status="Closed")
    admin = login(people.admin)
    refused = admin.post(f"/admin/cases/{open_case}/archive", follow_redirects=True)
    assert b"Only closed cases can be archived" in refused.data
    done = admin.post(f"/admin/cases/{closed_case}/archive", follow_redirects=True)
    assert b"has been archived" in done.data and b"Archived" in done.data
    blocked = login(people.staff).post(f"/cases/{closed_case}/status", data={"status": "In Progress"},
                                       follow_redirects=True)
    assert b"archived and can no longer be changed" in blocked.data
    blocked_note = login(people.staff).post(f"/cases/{closed_case}/notes", data={"note": "late"},
                                            follow_redirects=True)
    assert b"archived and can no longer be changed" in blocked_note.data
    assert b"Archive this case" not in admin.get(f"/admin/cases/{closed_case}").data
    active_list = admin.get("/admin/cases").data
    archived_list = admin.get("/admin/cases?archived=archived").data
    with app.app_context():
        ref = case_repo.get_case(closed_case)["reference"].encode()
    assert ref not in active_list and ref in archived_list
    assert ("case_archived", "success") in audit_actions(app)
    # The student keeps read access to their archived case (right of access).
    assert login(people.student).get(f"/student/cases/{closed_case}").status_code == 200


def test_it13_my_data_export_contains_only_own_data(app, people, login, make_case):
    """IT-13: JSON download has the student's own account and cases, no notes or hash."""
    mine = make_case(people.student, assign_to=people.staff, subject="My own request")
    make_case(people.other_student, subject="Somebody else's request")
    with app.app_context():
        from app.models import users as user_repo
        case_repo.add_note(case_repo.get_case(mine), user_repo.get_by_id(people.staff.id), "STAFF-ONLY-NOTE")
    c = login(people.student)
    assert b"My own request" in c.get("/student/my-data").data
    response = c.get("/student/my-data/download")
    assert response.mimetype == "application/json"
    assert "attachment" in response.headers["Content-Disposition"]
    data = json.loads(response.data)
    text = response.data.decode()
    assert data["account"]["email"] == people.student.email
    assert [c["subject"] for c in data["support_requests"]] == ["My own request"]
    assert "Somebody else" not in text and "STAFF-ONLY-NOTE" not in text and "$2b$" not in text
    assert ("data_export", "success") in audit_actions(app)


def test_staff_dashboard_filter(people, login, make_case):
    make_case(people.student, assign_to=people.staff, subject="Open one")
    make_case(people.student, assign_to=people.staff, subject="Closed one", status="Closed")
    staff = login(people.staff)
    closed = staff.get("/staff/?status=Closed").data
    assert b"Closed one" in closed and b"Open one" not in closed
    assert b"Open one" in staff.get("/staff/?status=Rubbish").data
