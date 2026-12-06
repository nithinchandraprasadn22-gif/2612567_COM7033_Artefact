# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Student area: submit requests, track own cases, reply, view own data.

Every route is limited to the Student role, and every case route goes
through load_case_for(), so a student can only ever reach their own cases.
Internal staff notes are never loaded in this blueprint.
"""

import json

from flask import Blueprint, Response, flash, redirect, render_template, url_for
from flask_login import current_user

from ..audit import record_event
from ..constants import (AUDIT_CASE_CREATED, AUDIT_CASE_MESSAGE_ADDED,
                         AUDIT_CASE_VIEWED, AUDIT_DATA_EXPORT, ROLE_STUDENT,
                         STATUS_CLOSED, STATUSES)
from ..forms.case_forms import CaseForm, ReplyForm
from ..models import cases as case_repo
from ..models import users as user_repo
from ..security.decorators import role_required
from ..security.permissions import load_case_for
from ..utils import now_iso

bp = Blueprint("student", __name__, url_prefix="/student")


@bp.route("/")
@role_required(ROLE_STUDENT)
def dashboard():
    my_cases = case_repo.list_cases_for_student(current_user.id)
    staff = user_repo.get_users_by_ids([c["assigned_staff_id"] for c in my_cases])
    counts = {status: 0 for status in STATUSES}
    for case in my_cases:
        if not case["is_archived"]:
            counts[case["status"]] += 1
    return render_template("student/dashboard.html", cases=my_cases, staff=staff, counts=counts)


@bp.route("/cases/new", methods=["GET", "POST"])
@role_required(ROLE_STUDENT)
def new_case():
    form = CaseForm()
    if form.validate_on_submit():
        case_id, reference = case_repo.create_case(
            student_user_id=current_user.id,  # owner always from the session
            category=form.category.data,
            subject=form.subject.data,
            description=form.description.data,
        )
        # Only the category goes into the audit log, never the text.
        record_event(AUDIT_CASE_CREATED, target_type="case", target_id=case_id,
                     details={"reference": reference, "category": form.category.data})
        flash(f"Your request {reference} has been submitted. A caseworker will be assigned soon.", "success")
        return redirect(url_for("student.case_detail", case_id=case_id))
    return render_template("student/new_case.html", form=form)


@bp.route("/cases/<int:case_id>")
@role_required(ROLE_STUDENT)
def case_detail(case_id):
    row = load_case_for(current_user, case_id)
    case = case_repo.decrypt_case(row)
    assignee = user_repo.get_by_id(case["assigned_staff_id"]) if case["assigned_staff_id"] else None
    timeline = case_repo.get_timeline(case_id, student_view=True)
    record_event(AUDIT_CASE_VIEWED, target_type="case", target_id=case_id)
    can_reply = not case["is_archived"] and case["status"] != STATUS_CLOSED
    return render_template("student/case_detail.html", case=case, assignee=assignee,
                           timeline=timeline, form=ReplyForm(), can_reply=can_reply)


@bp.route("/cases/<int:case_id>/reply", methods=["POST"])
@role_required(ROLE_STUDENT)
def reply(case_id):
    row = load_case_for(current_user, case_id)
    form = ReplyForm()
    if not form.validate_on_submit():
        for error in form.message.errors:
            flash(error, "error")
        return redirect(url_for("student.case_detail", case_id=case_id))
    try:
        status_changed = case_repo.student_reply(row, current_user, form.message.data)
    except case_repo.CaseRuleError as exc:
        flash(str(exc), "error")
        return redirect(url_for("student.case_detail", case_id=case_id))
    record_event(AUDIT_CASE_MESSAGE_ADDED, target_type="case", target_id=case_id,
                 details={"by": "student", "status_reopened": status_changed})
    flash("Your reply has been sent to the support team.", "success")
    return redirect(url_for("student.case_detail", case_id=case_id))


@bp.route("/my-data")
@role_required(ROLE_STUDENT)
def my_data():
    return render_template("student/my_data.html", cases=case_repo.export_for_student(current_user.id))


@bp.route("/my-data/download")
@role_required(ROLE_STUDENT)
def download_my_data():
    """Right of access (UK GDPR Article 15): a machine-readable copy of the
    student's own account and case data. No password hash, no internal notes."""
    payload = {
        "exported_at": now_iso(),
        "account": {
            "full_name": current_user.full_name,
            "email": current_user.email,
            "student_id": current_user.student_number,
            "course": current_user.course,
            "account_created_at": current_user.created_at,
            "privacy_notice_accepted_at": current_user.privacy_accepted_at,
            "last_login_at": current_user.last_login_at,
        },
        "support_requests": case_repo.export_for_student(current_user.id),
    }
    record_event(AUDIT_DATA_EXPORT, target_type="user", target_id=current_user.id)
    return Response(
        json.dumps(payload, indent=2, ensure_ascii=False),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=my-student-support-data.json"},
    )
