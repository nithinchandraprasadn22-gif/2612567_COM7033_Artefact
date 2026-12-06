# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Object-level authorisation for cases (protection against IDOR).

Role checks alone are not enough. A student is allowed to open "a case",
but only THEIR case. Without this check a student could change the number
in /student/cases/7 to /student/cases/8 and read another student's
wellbeing or disability details (insecure direct object reference).

Every route that loads a case calls load_case_for(), which decides using
the logged-in user from the session (never from request data):
- student -> only cases where they are the owner
- staff   -> only cases assigned to them
- admin   -> every case (oversight role)
"""

from flask import abort

from ..audit import record_event
from ..constants import AUDIT_ACCESS_DENIED, OUTCOME_DENIED, ROLE_ADMIN, ROLE_STAFF, ROLE_STUDENT
from ..models import cases as case_repo


def can_view_case(user, case):
    if user is None or case is None or not user.is_authenticated:
        return False
    if user.role == ROLE_ADMIN:
        return True
    if user.role == ROLE_STAFF:
        return case["assigned_staff_id"] == user.id
    if user.role == ROLE_STUDENT:
        return case["student_user_id"] == user.id
    return False  # unknown role: deny by default


def can_manage_case(user, case):
    """Change status, add notes or messages: assigned staff or admin, and
    only while the case is not archived."""
    if case is None or case["is_archived"]:
        return False
    if user.role == ROLE_ADMIN:
        return True
    return user.role == ROLE_STAFF and case["assigned_staff_id"] == user.id


def load_case_for(user, case_id):
    """Return the case row if the user may see it, otherwise stop the request.

    Students get 404 (Not Found) so they cannot even learn that a case with
    that number exists. Staff get 403 because they already know cases exist
    and the clear message helps them ask an admin for assignment. Both
    outcomes are audited so repeated probing is visible to administrators.
    """
    case = case_repo.get_case(case_id)
    if can_view_case(user, case):
        return case
    record_event(
        AUDIT_ACCESS_DENIED,
        outcome=OUTCOME_DENIED,
        target_type="case",
        target_id=case_id,
        details={"reason": "not_found" if case is None else "not_owner_or_assignee"},
    )
    if case is None or user.role == ROLE_STUDENT:
        abort(404)
    abort(403)
