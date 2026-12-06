# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""STRIDE - Spoofing. Can someone pretend to be another user?
(ST-01, ST-02, ST-04, ST-05, ST-06, ST-07, ST-08, ST-09, ST-26)"""

from datetime import timedelta

import pytest
from cryptography.fernet import Fernet

from app.models import users as user_repo
from app.utils import to_iso, utc_now
from tests.conftest import PASSWORD, audit_actions, build_app, csrf_token_from

PROTECTED_PAGES = ["/dashboard", "/account", "/account/password", "/student/", "/student/cases/new",
                   "/student/cases/1", "/student/my-data", "/student/my-data/download", "/staff/",
                   "/staff/cases/1", "/admin/", "/admin/cases", "/admin/cases/1", "/admin/users",
                   "/admin/users/new", "/admin/users/1", "/admin/audit"]


@pytest.mark.parametrize("path", PROTECTED_PAGES)
def test_st01_login_required_for_every_protected_page(client, path):
    """ST-01 (T-21): no protected page is served without a session."""
    response = client.get(path)
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


@pytest.mark.parametrize("path", ["/auth/logout", "/student/cases/1/reply", "/cases/1/status", "/cases/1/notes",
                                  "/admin/cases/1/assign", "/admin/cases/1/archive", "/admin/users/1/role",
                                  "/admin/audit/verify"])
def test_st01_login_required_for_every_action(client, path):
    response = client.post(path)
    assert response.status_code == 302 and "/auth/login" in response.headers["Location"]


def test_st02_account_locks_after_five_failures(app, people):
    """ST-02 (T-01): 5 wrong passwords lock the account; even the right password is then refused."""
    c = app.test_client()
    for _ in range(5):
        c.post("/auth/login", data={"email": people.student.email, "password": "guess-password-000"})
    with app.app_context():
        assert user_repo.get_by_id(people.student.id).is_locked()
    blocked = c.post("/auth/login", data={"email": people.student.email, "password": PASSWORD})
    assert blocked.status_code == 200 and b"Login failed" in blocked.data
    actions = audit_actions(app)
    assert actions.count(("login_failed", "failure")) == 6
    assert ("account_locked", "failure") in actions


def test_st02_lock_expires_after_fifteen_minutes(app, people):
    with app.app_context():
        locked_until = None
        for _ in range(5):
            locked_until = user_repo.record_failed_login(people.student.id, 5, 15)
    assert locked_until
    from app.utils import parse_iso
    minutes = (parse_iso(locked_until) - utc_now()).total_seconds() / 60
    assert 14 < minutes <= 15


def test_st04_same_message_for_unknown_email_and_wrong_password(app, people):
    """ST-04 (T-13): no user enumeration through login messages."""
    c = app.test_client()
    unknown = c.post("/auth/login", data={"email": "nobody@example.ac.uk", "password": "whatever-pass-1"})
    wrong = c.post("/auth/login", data={"email": people.student.email, "password": "whatever-pass-1"})
    assert unknown.status_code == wrong.status_code == 200
    extract = lambda r: r.data[r.data.index(b'<ul class="flashes"'):r.data.index(b"</ul>", r.data.index(b'<ul class="flashes"'))]
    assert extract(unknown) == extract(wrong)


def test_st05_passwords_stored_only_as_bcrypt_hashes(app, people, tmp_path):
    """ST-05 (T-11): the identity database never contains a plain password."""
    with app.app_context():
        stored = user_repo.get_by_id(people.student.id).password_hash
    assert stored.startswith("$2b$") and len(stored) == 60
    raw = (tmp_path / "identity.db").read_bytes()
    assert PASSWORD.encode() not in raw


def test_st06_session_is_renewed_at_login(app, people):
    """ST-06 (T-02): anything planted in the session before login is discarded."""
    c = app.test_client()
    with c.session_transaction() as sess:
        sess["planted_by_attacker"] = "fixation-value"
        sess["_user_id"] = "999:1"
    c.post("/auth/login", data={"email": people.student.email, "password": PASSWORD})
    with c.session_transaction() as sess:
        assert "planted_by_attacker" not in sess
        assert sess["_user_id"].startswith(f"{people.student.id}:")
        assert sess["login_at"] and sess["last_active"]


@pytest.mark.parametrize("field, delta", [("last_active", timedelta(minutes=16)),
                                          ("login_at", timedelta(hours=8, minutes=1))])
def test_st07_session_expires_after_idle_and_absolute_timeouts(app, people, login, field, delta):
    """ST-07 (T-02): 15 minutes idle or 8 hours in total ends the session."""
    c = login(people.student)
    assert c.get("/student/").status_code == 200
    with c.session_transaction() as sess:
        sess[field] = to_iso(utc_now() - delta)
    expired = c.get("/student/")
    assert expired.status_code == 302 and "/auth/login" in expired.headers["Location"]
    assert c.get("/student/").status_code == 302          # still logged out
    assert ("session_expired", "success") in audit_actions(app)


def test_st07_activity_keeps_session_alive(people, login):
    c = login(people.student)
    with c.session_transaction() as sess:
        sess["last_active"] = to_iso(utc_now() - timedelta(minutes=14))
    assert c.get("/student/").status_code == 200


def test_st07_session_without_timestamps_is_rejected(people, login):
    c = login(people.student)
    with c.session_transaction() as sess:
        del sess["last_active"]
    assert c.get("/student/").status_code == 302


def test_st08_cookie_flags_in_development_and_production(app, people, tmp_path):
    """ST-08 (T-02): HttpOnly and SameSite always; Secure in production."""
    response = app.test_client().post("/auth/login", data={"email": people.student.email, "password": PASSWORD})
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie

    prod = build_app(tmp_path / "prod", "production", SECRET_KEY="p" * 40, AUDIT_HMAC_KEY="q" * 40,
                     FIELD_ENCRYPTION_KEYS=Fernet.generate_key().decode())
    with prod.app_context():
        from app.security.passwords import hash_password
        user_repo.create_user("p@example.ac.uk", "Prod User", "staff", hash_password(PASSWORD))
    secure_client = prod.test_client()
    # Production keeps CSRF on; over HTTPS Flask-WTF also checks the Referer.
    token = csrf_token_from(secure_client.get("/auth/login", base_url="https://localhost").data)
    login = secure_client.post("/auth/login", data={"email": "p@example.ac.uk", "password": PASSWORD,
                                                    "csrf_token": token},
                               base_url="https://localhost", headers={"Referer": "https://localhost/auth/login"})
    assert login.status_code == 302
    prod_cookie = login.headers["Set-Cookie"]
    assert "Secure" in prod_cookie and "HttpOnly" in prod_cookie and "SameSite=Lax" in prod_cookie
    # Plain http is redirected to https in production.
    plain = prod.test_client().get("/auth/login")
    assert plain.status_code in (301, 302) and plain.headers["Location"].startswith("https://")


def test_st09_csrf_token_required_on_every_form(tmp_path):
    """ST-09 (T-03): with CSRF switched on, POSTs without a valid token are refused."""
    app = build_app(tmp_path, WTF_CSRF_ENABLED=True)
    with app.app_context():
        from app.security.passwords import hash_password
        user_repo.create_user("c@student.example.ac.uk", "Csrf Student", "student", hash_password(PASSWORD),
                              "2100009", "BSc")
    c = app.test_client()
    no_token = c.post("/auth/login", data={"email": "c@student.example.ac.uk", "password": PASSWORD})
    assert no_token.status_code == 400 and b"Form expired" in no_token.data

    token = csrf_token_from(c.get("/auth/login").data)
    assert c.post("/auth/login", data={"email": "c@student.example.ac.uk", "password": PASSWORD,
                                       "csrf_token": token}).status_code == 302

    case = {"category": "Academic", "subject": "Forged request", "description": "Submitted from another site.",
            "consent": "y"}
    assert c.post("/student/cases/new", data=case).status_code == 400
    assert c.post("/student/cases/new", data=dict(case, csrf_token="forged-token")).status_code == 400
    assert c.post("/auth/logout").status_code == 400                 # logout needs the token too
    page_token = csrf_token_from(c.get("/student/cases/new").data)
    assert c.post("/student/cases/new", data=dict(case, csrf_token=page_token)).status_code == 302


def test_st26_deactivated_user_is_signed_out_immediately(app, people, login):
    """ST-26 (T-01/T-21): deactivation ends the live session and blocks new logins."""
    c = login(people.staff)
    assert c.get("/staff/").status_code == 200
    with app.app_context():
        user_repo.set_active(people.staff.id, False)
    assert c.get("/staff/").status_code == 302
    again = app.test_client().post("/auth/login", data={"email": people.staff.email, "password": PASSWORD})
    assert b"Login failed" in again.data
