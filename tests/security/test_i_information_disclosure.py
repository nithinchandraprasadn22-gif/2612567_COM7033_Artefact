# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""STRIDE - Information disclosure. Can someone see data they should not?
(ST-10, ST-11, ST-12, ST-17, ST-19, ST-22)"""

import json

from app.models import cases as case_repo
from app.models import users as user_repo
from tests.conftest import audit_actions

SECRET_NOTE = "INTERNAL-ONLY: possible safeguarding referral"


def test_st10_idor_student_cannot_open_another_students_case(app, people, login, make_case):
    """ST-10 (T-09): changing the case number in the URL gives 'not found' and is audited."""
    theirs = make_case(people.other_student, subject="Ben's private request")
    intruder = login(people.student)
    for response in (intruder.get(f"/student/cases/{theirs}"),
                     intruder.post(f"/student/cases/{theirs}/reply", data={"message": "hello"})):
        assert response.status_code == 404
        assert b"Ben's private request" not in response.data
    # A case number that does not exist looks exactly the same.
    assert intruder.get("/student/cases/424242").status_code == 404
    assert ("access_denied", "denied") in audit_actions(app)
    with app.app_context():
        assert len(case_repo.get_timeline(theirs, student_view=True)) == 1   # no reply was added


def test_st10_idor_scan_of_many_ids_finds_nothing(people, login, make_case):
    ids = [make_case(people.other_student) for _ in range(3)]
    intruder = login(people.student)
    for case_id in range(1, max(ids) + 3):
        assert intruder.get(f"/student/cases/{case_id}").status_code == 404


def test_st11_internal_notes_never_reach_the_student(app, people, login, make_case):
    """ST-11 (T-10): notes are absent from every student page and from the export."""
    case_id = make_case(people.student, assign_to=people.staff)
    login(people.staff).post(f"/cases/{case_id}/notes", data={"note": SECRET_NOTE})
    student = login(people.student)
    for path in (f"/student/cases/{case_id}", "/student/", "/student/my-data", "/student/my-data/download"):
        body = student.get(path).data
        assert SECRET_NOTE.encode() not in body
        assert b"Internal staff notes" not in body
    with app.app_context():
        assert SECRET_NOTE not in json.dumps(case_repo.export_for_student(people.student.id))
    assert SECRET_NOTE.encode() in login(people.staff).get(f"/staff/cases/{case_id}").data


def test_st12_staff_cannot_open_cases_assigned_to_others(app, people, login, make_case):
    """ST-12 (T-15): caseworkers see only their own assignments; attempts are audited."""
    other = make_case(people.student, assign_to=people.other_staff, subject="Assigned to Lee")
    unassigned = make_case(people.student, subject="Nobody yet")
    staff = login(people.staff)
    assert staff.get(f"/staff/cases/{other}").status_code == 403
    assert staff.get(f"/staff/cases/{unassigned}").status_code == 403
    assert staff.get("/staff/cases/9999").status_code == 404
    dashboard = staff.get("/staff/").data
    assert b"Assigned to Lee" not in dashboard and b"Nobody yet" not in dashboard
    assert audit_actions(app).count(("access_denied", "denied")) == 3


def test_st17_stored_xss_is_escaped_everywhere(app, people, login, make_case):
    """ST-17 (T-12): script in a request, reply, note or name is shown as text."""
    payload = "<script>alert('xss')</script><img src=x onerror=alert(1)>"
    case_id = make_case(people.student, subject=f"Help {payload}", description=f"Details {payload} end",
                        assign_to=people.staff)
    login(people.student).post(f"/student/cases/{case_id}/reply", data={"message": payload})
    login(people.staff).post(f"/cases/{case_id}/notes", data={"note": payload})
    app.test_client().post("/auth/login", data={"email": f"{payload}@x.com", "password": "anything-at-all"})
    pages = [login(people.student).get(f"/student/cases/{case_id}"),
             login(people.student).get("/student/"),
             login(people.staff).get(f"/staff/cases/{case_id}"),
             login(people.admin).get(f"/admin/cases/{case_id}"),
             login(people.admin).get("/admin/cases"),
             login(people.admin).get("/admin/audit")]
    for page in pages:
        assert b"<script>alert" not in page.data
        assert b"<img src=x" not in page.data
    assert b"&lt;script&gt;" in pages[0].data
    assert "script-src 'self'" in pages[0].headers["Content-Security-Policy"]


def test_st19_sensitive_text_is_encrypted_in_the_database_file(app, people, make_case, tmp_path):
    """ST-19 (T-11): a stolen cases.db file does not reveal request text, messages or notes."""
    phrase = "diagnosed with severe anxiety disorder"
    case_id = make_case(people.student, subject="Confidential wellbeing subject",
                        description=f"I was {phrase} last year.", assign_to=people.staff)
    with app.app_context():
        staff = user_repo.get_by_id(people.staff.id)
        case_repo.add_note(case_repo.get_case(case_id), staff, "note mentions medication names")
        case_repo.change_status(case_repo.get_case(case_id), staff, "In Progress", "message about therapy sessions")
    raw = (tmp_path / "cases.db").read_bytes()
    for secret in (phrase, "Confidential wellbeing subject", "medication names", "therapy sessions"):
        assert secret.encode() not in raw
    assert b"gAAAAA" in raw                      # Fernet tokens are present instead


def test_st22_errors_do_not_reveal_internal_details(tmp_path):
    """ST-22 (T-13): an unexpected exception shows a generic page, no stack trace."""
    from tests.conftest import build_app
    app = build_app(tmp_path, PROPAGATE_EXCEPTIONS=False)

    @app.route("/boom")
    def boom():
        raise ZeroDivisionError("secret internal detail")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert b"Something went wrong" in response.data
    for leak in (b"Traceback", b"ZeroDivisionError", b"secret internal detail", b"site-packages"):
        assert leak not in response.data


def test_st22_not_found_and_method_pages_are_generic(client):
    assert b"Page not found" in client.get("/no/such/page").data
    response = client.put("/auth/login")
    assert response.status_code == 405 and b"not allowed" in response.data


def test_private_pages_are_not_cached(people, login, make_case):
    """Supports ST-11 on shared PCs: case pages carry Cache-Control: no-store."""
    case_id = make_case(people.student)
    response = login(people.student).get(f"/student/cases/{case_id}")
    assert response.headers["Cache-Control"] == "no-store"
