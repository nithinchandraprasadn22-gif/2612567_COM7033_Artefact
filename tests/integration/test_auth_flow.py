# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Integration tests: registration, login, logout and password change
through the Flask test client with real temporary databases
(IT-01, IT-02, IT-12)."""

from app.models import users as user_repo
from tests.conftest import PASSWORD, audit_actions

REGISTRATION = {
    "full_name": "Asha Verma",
    "email": "asha@student.example.ac.uk",
    "student_number": "2100001",
    "course": "BSc Nursing",
    "password": PASSWORD,
    "confirm_password": PASSWORD,
    "accept_privacy": "y",
}


def test_it01_registration_creates_student_with_hash(app, client):
    """IT-01: POST /auth/register writes a Student row with a bcrypt hash and consent time."""
    response = client.post("/auth/register", data=REGISTRATION)
    assert response.status_code == 302 and response.headers["Location"].endswith("/auth/login")
    with app.app_context():
        user = user_repo.get_by_email("asha@student.example.ac.uk")
    assert user.role == "student" and user.student_number == "2100001"
    assert user.password_hash.startswith("$2b$") and PASSWORD not in user.password_hash
    assert user.privacy_accepted_at
    assert ("register", "success") in audit_actions(app)


def test_it01_duplicate_registration_is_refused(app, client):
    client.post("/auth/register", data=REGISTRATION)
    again = client.post("/auth/register", data=dict(REGISTRATION, email="other@student.example.ac.uk"))
    assert b"could not be created" in again.data
    with app.app_context():
        assert user_repo.list_users()[1] == 1


def test_it01_registration_page_and_logged_in_redirects(client, people, login):
    assert client.get("/auth/register").status_code == 200
    assert client.get("/auth/login").status_code == 200
    student = login(people.student)
    assert student.get("/auth/register").headers["Location"].endswith("/dashboard")
    assert student.get("/auth/login").headers["Location"].endswith("/dashboard")
    assert student.get("/").headers["Location"].endswith("/dashboard")


def test_it02_login_routes_each_role_to_its_dashboard(people, login):
    """IT-02: dashboards per role after login."""
    expected = [(people.student, "/student/"), (people.staff, "/staff/"), (people.admin, "/admin/")]
    for user, path in expected:
        c = login(user)
        assert c.get("/dashboard").headers["Location"].endswith(path)
        assert c.get(path).status_code == 200


def test_it02_login_and_logout_are_audited(app, people, login):
    c = login(people.student)
    assert c.get("/account").status_code == 200
    out = c.post("/auth/logout")
    assert out.headers["Location"].endswith("/auth/login")
    assert c.get("/account").status_code == 302          # session is gone
    actions = audit_actions(app)
    assert ("login_success", "success") in actions and ("logout", "success") in actions
    with app.app_context():
        assert user_repo.get_by_id(people.student.id).last_login_at


def test_it02_logout_requires_post(people, login):
    c = login(people.student)
    assert c.get("/auth/logout").status_code == 405


def test_it12_change_password_flow(app, people, login):
    """IT-12: wrong current password refused; new password works; other sessions end."""
    first_device = login(people.student)
    second_device = login(people.student)
    wrong = first_device.post("/account/password", data={
        "current_password": "not-my-password", "new_password": "fresh-harbour-tulip-55",
        "confirm_password": "fresh-harbour-tulip-55"})
    assert b"current password is not correct" in wrong.data

    ok = first_device.post("/account/password", data={
        "current_password": PASSWORD, "new_password": "fresh-harbour-tulip-55",
        "confirm_password": "fresh-harbour-tulip-55"})
    assert ok.status_code == 302
    assert first_device.get("/student/").status_code == 200          # this device stays in
    assert second_device.get("/student/").status_code == 302         # other device signed out

    fresh = app.test_client()
    assert b"Login failed" in fresh.post("/auth/login", data={"email": people.student.email, "password": PASSWORD}).data
    assert fresh.post("/auth/login", data={"email": people.student.email,
                                           "password": "fresh-harbour-tulip-55"}).status_code == 302
    actions = audit_actions(app)
    assert ("password_changed", "failure") in actions and ("password_changed", "success") in actions


def test_it12_new_password_must_differ_and_follow_policy(people, login):
    c = login(people.student)
    same = c.post("/account/password", data={"current_password": PASSWORD, "new_password": PASSWORD,
                                              "confirm_password": PASSWORD})
    assert b"must be different" in same.data
    weak = c.post("/account/password", data={"current_password": PASSWORD, "new_password": "short",
                                              "confirm_password": "short"})
    assert b"at least 12" in weak.data
    assert c.get("/account/password").status_code == 200


def test_public_pages_render(client):
    assert b"Ask for support" in client.get("/").data
    assert b"special category data" in client.get("/privacy").data
