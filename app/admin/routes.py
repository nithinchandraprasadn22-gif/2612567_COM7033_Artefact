# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Administrator area: oversight of all cases, users and the audit log.

Every route here is limited to the Administrator role. Changes that could
lock the service out (removing the last administrator, an admin demoting
or deactivating themselves) are refused, and every change is audited.
"""

import secrets
from datetime import timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from wtforms.fields.choices import SelectChoice

from .. import audit
from ..audit import record_event
from ..constants import (AUDIT_ACCESS_DENIED, AUDIT_ACCOUNT_UNLOCKED, AUDIT_ACTIONS,
                         AUDIT_AUDIT_VERIFIED, AUDIT_CASE_ARCHIVED,
                         AUDIT_CASE_ASSIGNED, AUDIT_CASE_VIEWED,
                         AUDIT_LOGIN_FAILED, AUDIT_PASSWORD_RESET,
                         AUDIT_ROLE_CHANGED, AUDIT_USER_ACTIVATED,
                         AUDIT_USER_CREATED, AUDIT_USER_DEACTIVATED,
                         CATEGORIES, OUTCOME_DENIED, OUTCOME_FAILURE, OUTCOME_SUCCESS, OUTCOMES,
                         ROLE_ADMIN, ROLE_LABELS, ROLE_STAFF, ROLE_STUDENT, ROLES, STAFF_ROLES, STATUSES)
from ..forms.admin_forms import AdminUserForm, RoleForm
from ..forms.case_forms import AssignForm, ConfirmForm
from ..models import cases as case_repo
from ..models import users as user_repo
from ..security.decorators import role_required
from ..security.passwords import hash_password
from ..security.permissions import can_manage_case, load_case_for
from ..utils import to_iso, utc_now
from ..views import case_manage_context

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _page_number():
    """Read ?page= safely: anything that is not a positive number becomes 1."""
    try:
        return max(int(request.args.get("page", 1)), 1)
    except (TypeError, ValueError):
        return 1


def _temporary_password():
    """16 random URL-safe characters from the OS secure random generator."""
    return secrets.token_urlsafe(12)


def _staff_choices():
    """Active caseworkers, with an empty first option so that nobody is
    assigned by accident. Value 0 fails DataRequired on submit."""
    return [SelectChoice(0, "Choose a caseworker")] + [SelectChoice(s.id, s.full_name)
                                                       for s in user_repo.list_active_staff()]


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------

@bp.route("/")
@role_required(ROLE_ADMIN)
def dashboard():
    since = to_iso(utc_now() - timedelta(hours=24))
    return render_template(
        "admin/dashboard.html",
        status_counts=case_repo.count_by_status(),
        unassigned=case_repo.count_unassigned(),
        archived=case_repo.count_archived(),
        role_counts=user_repo.count_by_role(),
        locked=user_repo.count_locked(),
        failed_logins=audit.count_events(AUDIT_LOGIN_FAILED, OUTCOME_FAILURE, since),
        denied=audit.count_events(AUDIT_ACCESS_DENIED, OUTCOME_DENIED, since),
        recent=audit.recent_events(8),
    )


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

@bp.route("/cases")
@role_required(ROLE_ADMIN)
def cases():
    # Every filter value is checked against an allow-list before use.
    status = request.args.get("status") if request.args.get("status") in STATUSES else None
    category = request.args.get("category") if request.args.get("category") in CATEGORIES else None
    archived = request.args.get("archived") if request.args.get("archived") in ("active", "archived", "all") else "active"
    assigned_arg = request.args.get("assigned", "")
    assigned = "unassigned" if assigned_arg == "unassigned" else (int(assigned_arg) if assigned_arg.isdigit() else None)
    reference = (request.args.get("q") or "").strip()[:40] or None
    page = _page_number()
    per_page = 20

    case_list, total = case_repo.list_cases_admin(status, category, assigned, archived, reference, page, per_page)
    people = user_repo.get_users_by_ids(
        [c["student_user_id"] for c in case_list] + [c["assigned_staff_id"] for c in case_list]
    )
    filters = {"status": status or "", "category": category or "", "archived": archived,
               "assigned": assigned_arg if assigned is not None else "", "q": reference or ""}
    return render_template("admin/cases.html", cases=case_list, people=people, total=total, page=page,
                           per_page=per_page, filters=filters, staff=user_repo.list_active_staff())


@bp.route("/cases/<int:case_id>")
@role_required(ROLE_ADMIN)
def case_detail(case_id):
    row = load_case_for(current_user, case_id)
    record_event(AUDIT_CASE_VIEWED, target_type="case", target_id=case_id)
    assign_form = AssignForm()
    assign_form.staff_id.choices = _staff_choices()
    if row["assigned_staff_id"]:
        assign_form.staff_id.data = row["assigned_staff_id"]
    context = case_manage_context(
        row, can_manage=can_manage_case(current_user, row),
        extra={"assign_form": assign_form, "archive_form": ConfirmForm()},
    )
    return render_template("admin/case_detail.html", **context)


@bp.route("/cases/<int:case_id>/assign", methods=["POST"])
@role_required(ROLE_ADMIN)
def assign_case(case_id):
    row = load_case_for(current_user, case_id)
    form = AssignForm()
    form.staff_id.choices = _staff_choices()
    if not form.validate_on_submit():
        flash("Please choose an active caseworker.", "error")
        return redirect(url_for("admin.case_detail", case_id=case_id))
    try:
        staff = case_repo.assign_case(row, form.staff_id.data, current_user)
    except case_repo.CaseRuleError as exc:
        flash(str(exc), "error")
        return redirect(url_for("admin.case_detail", case_id=case_id))
    record_event(AUDIT_CASE_ASSIGNED, target_type="case", target_id=case_id,
                 details={"from_staff_id": row["assigned_staff_id"], "to_staff_id": staff.id})
    flash(f"Case {row['reference']} is now assigned to {staff.full_name}.", "success")
    return redirect(url_for("admin.case_detail", case_id=case_id))


@bp.route("/cases/<int:case_id>/archive", methods=["POST"])
@role_required(ROLE_ADMIN)
def archive_case(case_id):
    row = load_case_for(current_user, case_id)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    try:
        case_repo.archive_case(row, current_user)
    except case_repo.CaseRuleError as exc:
        flash(str(exc), "error")
        return redirect(url_for("admin.case_detail", case_id=case_id))
    record_event(AUDIT_CASE_ARCHIVED, target_type="case", target_id=case_id,
                 details={"reference": row["reference"]})
    flash(f"Case {row['reference']} has been archived. It is now read-only.", "success")
    return redirect(url_for("admin.case_detail", case_id=case_id))


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

@bp.route("/users")
@role_required(ROLE_ADMIN)
def users():
    role = request.args.get("role") if request.args.get("role") in ROLES else None
    search = (request.args.get("q") or "").strip()[:100] or None
    page = _page_number()
    per_page = 25
    user_list, total = user_repo.list_users(role, search, page, per_page)
    open_cases = {u.id: case_repo.count_open_for_staff(u.id) for u in user_list if u.role == ROLE_STAFF}
    return render_template("admin/users.html", users=user_list, total=total, page=page, per_page=per_page,
                           filters={"role": role or "", "q": search or ""}, open_cases=open_cases)


@bp.route("/users/new", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def new_user():
    form = AdminUserForm()
    if form.validate_on_submit():
        is_student = form.role.data == ROLE_STUDENT
        if user_repo.email_exists(form.email.data) or (
                is_student and user_repo.student_number_exists(form.student_number.data)):
            flash("An account with this email address or Student ID already exists.", "error")
            return render_template("admin/user_form.html", form=form)
        temp_password = _temporary_password()
        user_id = user_repo.create_user(
            email=form.email.data,
            full_name=form.full_name.data,
            role=form.role.data,
            password_hash=hash_password(temp_password),
            student_number=form.student_number.data if is_student else None,
            course=form.course.data if is_student else None,
            must_change_password=True,
        )
        record_event(AUDIT_USER_CREATED, target_type="user", target_id=user_id,
                     details={"role": form.role.data})
        # Rendered directly (not redirected and not flashed) so the password
        # is never stored in the session cookie. The page is no-store.
        return render_template("admin/temp_password.html", user=user_repo.get_by_id(user_id),
                               temp_password=temp_password, created=True)
    return render_template("admin/user_form.html", form=form)


def _load_user_or_404(user_id):
    user = user_repo.get_by_id(user_id)
    if user is None:
        abort(404)
    return user


@bp.route("/users/<int:user_id>")
@role_required(ROLE_ADMIN)
def user_detail(user_id):
    user = _load_user_or_404(user_id)
    role_form = RoleForm(role=user.role if user.role in STAFF_ROLES else ROLE_STAFF)
    open_cases = case_repo.count_open_for_staff(user.id) if user.role == ROLE_STAFF else 0
    return render_template("admin/user_detail.html", user=user, role_form=role_form,
                           action_form=ConfirmForm(), open_cases=open_cases)


def _is_last_active_admin(user):
    return user.role == ROLE_ADMIN and user.is_active and user_repo.count_active_admins() <= 1


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@role_required(ROLE_ADMIN)
def change_role(user_id):
    user = _load_user_or_404(user_id)
    form = RoleForm()
    if not form.validate_on_submit():
        flash("Please choose a valid role.", "error")
    elif user.id == current_user.id:
        flash("You cannot change your own role. Ask another administrator.", "error")
    elif user.role not in STAFF_ROLES:
        flash("Student accounts cannot be given staff or administrator roles. Create a separate staff account instead.", "error")
    elif form.role.data == user.role:
        flash(f"{user.full_name} already has this role.", "info")
    elif _is_last_active_admin(user):
        flash("This is the last active administrator. Create another administrator first.", "error")
    else:
        user_repo.set_role(user.id, form.role.data)
        record_event(AUDIT_ROLE_CHANGED, target_type="user", target_id=user.id,
                     details={"from": user.role, "to": form.role.data})
        flash(f"{user.full_name} is now {ROLE_LABELS[form.role.data]}. Their existing sessions have been ended.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.route("/users/<int:user_id>/deactivate", methods=["POST"])
@role_required(ROLE_ADMIN)
def deactivate_user(user_id):
    user = _load_user_or_404(user_id)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "error")
    elif not user.is_active:
        flash("This account is already deactivated.", "info")
    elif _is_last_active_admin(user):
        flash("This is the last active administrator and cannot be deactivated.", "error")
    else:
        user_repo.set_active(user.id, False)
        record_event(AUDIT_USER_DEACTIVATED, target_type="user", target_id=user.id)
        open_cases = case_repo.count_open_for_staff(user.id) if user.role == ROLE_STAFF else 0
        message = f"{user.full_name} has been deactivated and signed out."
        if open_cases:
            message += f" They still have {open_cases} open case(s). Please reassign them."
        flash(message, "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.route("/users/<int:user_id>/activate", methods=["POST"])
@role_required(ROLE_ADMIN)
def activate_user(user_id):
    user = _load_user_or_404(user_id)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    if user.is_active:
        flash("This account is already active.", "info")
    else:
        user_repo.set_active(user.id, True)
        record_event(AUDIT_USER_ACTIVATED, target_type="user", target_id=user.id)
        flash(f"{user.full_name} has been reactivated.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.route("/users/<int:user_id>/unlock", methods=["POST"])
@role_required(ROLE_ADMIN)
def unlock_user(user_id):
    user = _load_user_or_404(user_id)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    user_repo.unlock(user.id)
    record_event(AUDIT_ACCOUNT_UNLOCKED, target_type="user", target_id=user.id)
    flash(f"{user.full_name}'s account has been unlocked.", "success")
    return redirect(url_for("admin.user_detail", user_id=user.id))


@bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@role_required(ROLE_ADMIN)
def reset_password(user_id):
    """For a user who has forgotten their password (there is no email
    service in version 1). The new password is shown once and must be
    changed at the next login."""
    user = _load_user_or_404(user_id)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    if user.id == current_user.id:
        flash("Use 'Change password' on your account page to change your own password.", "error")
        return redirect(url_for("admin.user_detail", user_id=user.id))
    temp_password = _temporary_password()
    user_repo.update_password(user.id, hash_password(temp_password), must_change=True)
    record_event(AUDIT_PASSWORD_RESET, target_type="user", target_id=user.id)
    return render_template("admin/temp_password.html", user=user_repo.get_by_id(user.id),
                           temp_password=temp_password, created=False)


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------

@bp.route("/audit")
@role_required(ROLE_ADMIN)
def audit_log():
    action = request.args.get("action") if request.args.get("action") in AUDIT_ACTIONS else None
    outcome = request.args.get("outcome") if request.args.get("outcome") in OUTCOMES else None
    actor = (request.args.get("actor") or "").strip()[:100] or None
    page = _page_number()
    per_page = 50
    events, total = audit.list_events(action, outcome, actor, page, per_page)
    return render_template("admin/audit.html", events=events, total=total, page=page, per_page=per_page,
                           filters={"action": action or "", "outcome": outcome or "", "actor": actor or ""},
                           actions=sorted(AUDIT_ACTIONS), outcomes=OUTCOMES,
                           verify_form=ConfirmForm(), result=None)


@bp.route("/audit/verify", methods=["POST"])
@role_required(ROLE_ADMIN)
def verify_audit():
    if not ConfirmForm().validate_on_submit():
        abort(400)
    result = audit.verify_chain()
    record_event(AUDIT_AUDIT_VERIFIED, outcome=OUTCOME_SUCCESS if result["ok"] else OUTCOME_FAILURE,
                 details={"checked": result["checked"], "first_bad_id": result["first_bad_id"]})
    events, total = audit.list_events(page=1, per_page=50)
    return render_template("admin/audit.html", events=events, total=total, page=1, per_page=50,
                           filters={"action": "", "outcome": "", "actor": ""},
                           actions=sorted(AUDIT_ACTIONS), outcomes=OUTCOMES,
                           verify_form=ConfirmForm(), result=result)
