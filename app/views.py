# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Helpers that prepare data for templates used by more than one blueprint."""

from .forms.case_forms import NoteForm, StatusForm
from .models import cases as case_repo
from .models import users as user_repo


def case_manage_context(row, can_manage, extra=None):
    """Everything the staff/admin case page needs.

    This is only called from staff and admin routes, after the object-level
    check, so it is safe to load the internal notes here.
    """
    case = case_repo.decrypt_case(row)
    status_form = StatusForm(status=case["status"])
    context = {
        "case": case,
        "student": user_repo.get_by_id(case["student_user_id"]),
        "assignee": user_repo.get_by_id(case["assigned_staff_id"]) if case["assigned_staff_id"] else None,
        "timeline": case_repo.get_timeline(case["id"], student_view=False),
        "notes": case_repo.get_notes(case["id"]),
        "can_manage": can_manage,
        "status_form": status_form,
        "note_form": NoteForm(),
    }
    if extra:
        context.update(extra)
    return context
