# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""STRIDE - Denial of service. Can someone make the service unavailable?
(ST-03, ST-24)"""

from tests.conftest import build_app


def test_st03_login_is_rate_limited(tmp_path):
    """ST-03 (T-16): more than 10 login attempts a minute from one address gets HTTP 429."""
    app = build_app(tmp_path, RATELIMIT_ENABLED=True)
    c = app.test_client()
    env = {"REMOTE_ADDR": "203.0.113.10"}
    codes = [c.post("/auth/login", data={"email": f"x{i}@example.ac.uk", "password": "guess-guess-1"},
                    environ_base=env).status_code for i in range(11)]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429
    limited = c.post("/auth/login", data={"email": "y@example.ac.uk", "password": "p"}, environ_base=env)
    assert b"Too many requests" in limited.data
    # Another address is not affected, and GET (reading the form) is not limited.
    assert c.post("/auth/login", data={"email": "z@example.ac.uk", "password": "guess-guess-1"},
                  environ_base={"REMOTE_ADDR": "203.0.113.11"}).status_code == 200
    assert c.get("/auth/login", environ_base=env).status_code == 200


def test_st03_registration_is_rate_limited(tmp_path):
    app = build_app(tmp_path, RATELIMIT_ENABLED=True)
    c = app.test_client()
    env = {"REMOTE_ADDR": "203.0.113.20"}
    codes = [c.post("/auth/register", data={"email": "bad"}, environ_base=env).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429


def test_st24_oversized_request_is_rejected(client):
    """ST-24 (T-17): a body over 64 KB is refused before any processing."""
    big = "A" * (70 * 1024)
    response = client.post("/auth/login", data={"email": "a@example.ac.uk", "password": big})
    assert response.status_code == 413
    assert b"too large" in response.data


def test_st24_field_limits_stop_large_stored_text(app, people, login):
    from app.models import cases as case_repo
    response = login(people.student).post("/student/cases/new", data={
        "category": "Other", "subject": "S" * 121, "description": "D" * 4001, "consent": "y"})
    assert response.status_code == 200
    with app.app_context():
        assert case_repo.list_cases_for_student(people.student.id) == []


def test_st24_pagination_handles_hostile_page_numbers(people, login):
    admin = login(people.admin)
    for page in ("-5", "0", "99999999", "abc", "1e9"):
        assert admin.get(f"/admin/users?page={page}").status_code == 200
        assert admin.get(f"/admin/audit?page={page}").status_code == 200
        assert admin.get(f"/admin/cases?page={page}").status_code == 200
