# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Shared pages: home, privacy notice, dashboard redirect and account."""

from flask import Blueprint, flash, redirect, render_template, session, url_for
from flask_login import current_user, login_required, login_user

from ..audit import record_event
from ..constants import AUDIT_PASSWORD_CHANGED, OUTCOME_FAILURE
from ..forms.auth_forms import ChangePasswordForm
from ..models import users
from ..security.passwords import hash_password, verify_password
from ..utils import now_iso

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("index.html")


@bp.route("/privacy")
def privacy():
    return render_template("privacy.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    """Send each role to its own home page."""
    if current_user.is_student:
        return redirect(url_for("student.dashboard"))
    if current_user.is_staff:
        return redirect(url_for("staff.dashboard"))
    return redirect(url_for("admin.dashboard"))


@bp.route("/account")
@login_required
def account():
    return render_template("account/account.html")


@bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not verify_password(form.current_password.data, current_user.password_hash):
            record_event(AUDIT_PASSWORD_CHANGED, outcome=OUTCOME_FAILURE,
                         target_type="user", target_id=current_user.id,
                         details={"reason": "wrong_current_password"})
            form.current_password.errors.append("Your current password is not correct.")
            return render_template("account/change_password.html", form=form)

        users.update_password(current_user.id, hash_password(form.new_password.data))
        record_event(AUDIT_PASSWORD_CHANGED, target_type="user", target_id=current_user.id)

        # update_password() raised the session version, which ends every
        # other session of this user (for example on another PC). We start a
        # new session here so the user stays logged in on this device.
        user = users.get_by_id(current_user.id)
        session.clear()
        login_user(user, remember=False, fresh=True)
        session.permanent = True
        session["login_at"] = now_iso()
        session["last_active"] = session["login_at"]
        flash("Your password has been changed. Any other sessions have been signed out.", "success")
        return redirect(url_for("main.dashboard"))
    return render_template("account/change_password.html", form=form)
