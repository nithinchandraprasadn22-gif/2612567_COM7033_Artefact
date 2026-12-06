# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Authentication routes: register, log in and log out.

Threats handled here (see the STRIDE table in the Design Document):
- T-01 password guessing: bcrypt, account lockout, rate limiting
- T-02 session fixation: the old session is cleared before login
- T-13 user enumeration: one generic message and equal timing
- T-20 role escalation: self-registration always creates a Student
- T-23 open redirect: the `next` value is checked before use
"""

import sqlite3

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)
from flask_login import current_user, login_required, login_user, logout_user

from ..audit import record_event
from ..constants import (AUDIT_ACCOUNT_LOCKED, AUDIT_LOGIN_FAILED,
                         AUDIT_LOGIN_SUCCESS, AUDIT_LOGOUT, AUDIT_REGISTER,
                         OUTCOME_FAILURE, ROLE_STUDENT)
from ..extensions import limiter
from ..forms.auth_forms import LoginForm, RegistrationForm
from ..models import users
from ..security.passwords import dummy_verify, hash_password, verify_password
from ..security.redirects import is_safe_redirect
from ..utils import now_iso

bp = Blueprint("auth", __name__, url_prefix="/auth")

# The same text is shown for every kind of failure, so an attacker cannot
# tell whether an email is registered, wrong, locked or deactivated.
GENERIC_LOGIN_ERROR = (
    "Login failed. Please check your email address and password. "
    "For your security, an account is locked for 15 minutes after 5 failed attempts."
)


def _login_limit():
    return current_app.config["LOGIN_RATE_LIMIT"]


def _register_limit():
    return current_app.config["REGISTER_RATE_LIMIT"]


def _fail_login(user, email, reason):
    """Record a failed login and show the generic message."""
    if user is None:
        record_event(AUDIT_LOGIN_FAILED, outcome=OUTCOME_FAILURE, actor_email=email,
                     details={"reason": reason})
    else:
        record_event(AUDIT_LOGIN_FAILED, outcome=OUTCOME_FAILURE, actor_id=user.id,
                     actor_email=user.email, actor_role=user.role, details={"reason": reason})
    flash(GENERIC_LOGIN_ERROR, "error")


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit(_login_limit, methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data
        password = form.password.data
        user = users.get_by_email(email)

        if user is None:
            # Spend the same time as a real password check (no timing leak).
            dummy_verify(password)
            _fail_login(None, email, "unknown_account")
            return render_template("auth/login.html", form=form)

        if user.is_locked():
            # A locked account is refused even with the right password.
            dummy_verify(password)
            _fail_login(user, email, "account_locked")
            return render_template("auth/login.html", form=form)

        if not verify_password(password, user.password_hash):
            locked_until = users.record_failed_login(
                user.id,
                current_app.config["LOCKOUT_THRESHOLD"],
                current_app.config["LOCKOUT_MINUTES"],
            )
            _fail_login(user, email, "wrong_password")
            if locked_until:
                record_event(AUDIT_ACCOUNT_LOCKED, outcome=OUTCOME_FAILURE, actor_id=user.id,
                             actor_email=user.email, actor_role=user.role, target_type="user",
                             target_id=user.id, details={"locked_until": locked_until})
            return render_template("auth/login.html", form=form)

        if not user.is_active:
            _fail_login(user, email, "account_inactive")
            return render_template("auth/login.html", form=form)

        # ---- Successful login -------------------------------------------
        users.record_successful_login(user.id)
        user = users.get_by_id(user.id)
        # Session fixation defence: throw away everything in the old session
        # (including any session id an attacker planted) and start fresh.
        session.clear()
        login_user(user, remember=False, fresh=True)
        session.permanent = True
        session["login_at"] = now_iso()
        session["last_active"] = session["login_at"]
        record_event(AUDIT_LOGIN_SUCCESS, actor_id=user.id, actor_email=user.email, actor_role=user.role)

        next_url = request.args.get("next")
        if next_url and is_safe_redirect(next_url):
            return redirect(next_url)
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", form=form)


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit(_register_limit, methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        duplicate_message = ("An account could not be created with these details. If you already "
                             "have an account, please log in or contact the Student Support team.")
        if users.email_exists(form.email.data) or users.student_number_exists(form.student_number.data):
            flash(duplicate_message, "error")
            return render_template("auth/register.html", form=form)
        try:
            user_id = users.create_user(
                email=form.email.data,
                full_name=form.full_name.data,
                role=ROLE_STUDENT,  # fixed on the server, never taken from the request
                password_hash=hash_password(form.password.data),
                student_number=form.student_number.data,
                course=form.course.data,
                privacy_accepted=True,
            )
        except sqlite3.IntegrityError:
            # Two people registered the same details at the same moment.
            flash(duplicate_message, "error")
            return render_template("auth/register.html", form=form)

        record_event(AUDIT_REGISTER, actor_id=user_id, actor_email=form.email.data,
                     actor_role=ROLE_STUDENT, target_type="user", target_id=user_id)
        flash("Your account has been created. You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    # Logout is POST only and protected by the CSRF token, so another site
    # cannot log a user out (or confuse the session) with a simple link.
    record_event(AUDIT_LOGOUT)
    logout_user()
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
