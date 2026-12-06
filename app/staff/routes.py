# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Support staff area: assigned cases only.

A caseworker sees the cases an administrator has assigned to them, can
open those cases (with the full history and internal notes) and can work
on them through the shared casework actions. Cases assigned to other
caseworkers are refused by load_case_for() and the attempt is audited.
"""

from flask import Blueprint, render_template, request
from flask_login import current_user

from ..audit import record_event
from ..constants import AUDIT_CASE_VIEWED, ROLE_STAFF, STATUSES
from ..models import cases as case_repo
from ..models import users as user_repo
from ..security.decorators import role_required
from ..security.permissions import can_manage_case, load_case_for
from ..views import case_manage_context

bp = Blueprint("staff", __name__, url_prefix="/staff")


@bp.route("/")
@role_required(ROLE_STAFF)
def dashboard():
    status = request.args.get("status")
    status = status if status in STATUSES else None
    my_cases = case_repo.list_cases_for_staff(current_user.id, status)
    students = user_repo.get_users_by_ids([c["student_user_id"] for c in my_cases])
    counts = case_repo.count_by_status(current_user.id)
    return render_template("staff/dashboard.html", cases=my_cases, students=students,
                           counts=counts, selected_status=status)


@bp.route("/cases/<int:case_id>")
@role_required(ROLE_STAFF)
def case_detail(case_id):
    row = load_case_for(current_user, case_id)
    record_event(AUDIT_CASE_VIEWED, target_type="case", target_id=case_id)
    context = case_manage_context(row, can_manage=can_manage_case(current_user, row))
    return render_template("shared/case_manage.html", **context)
