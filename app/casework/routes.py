# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Casework actions shared by support staff and administrators.

These POST routes change a case: update the status (with an optional
message to the student) and add an internal staff note. They sit in one
blueprint so the same checks apply to both roles:
1. role_required(staff, admin)     -> students can never reach them
2. load_case_for()                 -> staff only on cases assigned to them
3. can_manage_case()               -> archived cases are read-only
4. CSRF token (CSRFProtect)        -> request must come from our own form
"""

from flask import Blueprint, flash, redirect, url_for
from flask_login import current_user

from ..audit import record_event
from ..constants import (AUDIT_CASE_MESSAGE_ADDED, AUDIT_CASE_STATUS_CHANGED,
                         AUDIT_NOTE_ADDED, ROLE_ADMIN, ROLE_STAFF)
from ..forms.case_forms import NoteForm, StatusForm
from ..models import cases as case_repo
from ..security.decorators import role_required
from ..security.permissions import can_manage_case, load_case_for

bp = Blueprint("casework", __name__, url_prefix="/cases")


def case_page(case_id):
    """The case page for the current role."""
    if current_user.is_admin:
        return url_for("admin.case_detail", case_id=case_id)
    return url_for("staff.case_detail", case_id=case_id)


def _load_manageable_case(case_id):
    case = load_case_for(current_user, case_id)
    if not can_manage_case(current_user, case):
        flash("This case is archived and can no longer be changed.", "error")
        return None
    return case


@bp.route("/<int:case_id>/status", methods=["POST"])
@role_required(ROLE_STAFF, ROLE_ADMIN)
def update_status(case_id):
    case = _load_manageable_case(case_id)
    if case is None:
        return redirect(case_page(case_id))
    form = StatusForm()
    if not form.validate_on_submit():
        for field in (form.status, form.message):
            for error in field.errors:
                flash(f"{field.label.text}: {error}", "error")
        return redirect(case_page(case_id))
    new_status = form.status.data
    message = form.message.data or None
    try:
        old_status = case_repo.change_status(case, current_user, new_status, message)
    except case_repo.CaseRuleError as exc:
        flash(str(exc), "error")
        return redirect(case_page(case_id))

    if old_status == new_status:
        record_event(AUDIT_CASE_MESSAGE_ADDED, target_type="case", target_id=case_id,
                     details={"by": current_user.role})
        flash("Your message has been added to the case.", "success")
    else:
        record_event(AUDIT_CASE_STATUS_CHANGED, target_type="case", target_id=case_id,
                     details={"from": old_status, "to": new_status, "message_sent": bool(message)})
        flash(f"Status changed from {old_status} to {new_status}.", "success")
    return redirect(case_page(case_id))


@bp.route("/<int:case_id>/notes", methods=["POST"])
@role_required(ROLE_STAFF, ROLE_ADMIN)
def add_note(case_id):
    case = _load_manageable_case(case_id)
    if case is None:
        return redirect(case_page(case_id))
    form = NoteForm()
    if not form.validate_on_submit():
        for error in form.note.errors:
            flash(f"Internal note: {error}", "error")
        return redirect(case_page(case_id))
    # _load_manageable_case() has already refused archived cases, which is
    # the only rule add_note() checks.
    case_repo.add_note(case, current_user, form.note.data)
    # The note text itself is never written to the audit log.
    record_event(AUDIT_NOTE_ADDED, target_type="case", target_id=case_id)
    flash("Internal note saved. It is visible to staff only.", "success")
    return redirect(case_page(case_id))
