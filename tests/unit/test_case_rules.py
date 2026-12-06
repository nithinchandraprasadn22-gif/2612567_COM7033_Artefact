# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for case workflow rules and references (UT-07, UT-08)."""

import pytest

from app.constants import ALLOWED_TRANSITIONS, ROLE_STAFF, STATUSES
from app.models import cases as case_repo
from app.models import users as user_repo


def test_ut08_reference_format():
    """UT-08: references are readable and zero padded."""
    assert case_repo.make_reference(7, 2026) == "SSC-2026-00007"
    assert case_repo.make_reference(12345, 2027) == "SSC-2027-12345"


def test_ut08_created_case_gets_reference_and_history(app, people, make_case):
    case_id = make_case(people.student)
    with app.app_context():
        case = case_repo.get_case(case_id)
        timeline = case_repo.get_timeline(case_id, student_view=True)
    assert case["reference"].startswith("SSC-") and case["reference"].endswith(f"{case_id:05d}")
    assert case["status"] == "New" and case["consent_at"]
    assert [t["event_type"] for t in timeline] == ["created"]


@pytest.mark.parametrize("old,new", [(o, n) for o in STATUSES for n in STATUSES if o != n])
def test_ut07_only_allowed_transitions_are_accepted(app, people, make_case, old, new):
    """UT-07: every pair of statuses is checked against the workflow table."""
    case_id = make_case(people.student, assign_to=people.staff,
                        status=None if old == "New" else old)
    with app.app_context():
        staff = user_repo.get_by_id(people.staff.id)
        case = case_repo.get_case(case_id)
        assert case["status"] == old
        if new in ALLOWED_TRANSITIONS[old]:
            case_repo.change_status(case, staff, new)
            assert case_repo.get_case(case_id)["status"] == new
        else:
            with pytest.raises(case_repo.CaseRuleError):
                case_repo.change_status(case, staff, new)


def test_ut07_same_status_needs_a_message(app, people, make_case):
    case_id = make_case(people.student, assign_to=people.staff)
    with app.app_context():
        staff = user_repo.get_by_id(people.staff.id)
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.change_status(case_repo.get_case(case_id), staff, "New")
        case_repo.change_status(case_repo.get_case(case_id), staff, "New", "Just a note to the student")
        assert case_repo.get_timeline(case_id, student_view=True)[-1]["message"] == "Just a note to the student"


def test_ut07_invalid_status_and_category_rejected(app, people, make_case):
    case_id = make_case(people.student)
    with app.app_context():
        staff = user_repo.get_by_id(people.staff.id)
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.change_status(case_repo.get_case(case_id), staff, "Approved")
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.create_case(people.student.id, "Hacking", "Subject here", "Description long enough here")


def test_ut07_archived_case_is_read_only(app, people, make_case):
    case_id = make_case(people.student, assign_to=people.staff, status="Closed")
    with app.app_context():
        admin = user_repo.get_by_id(people.admin.id)
        staff = user_repo.get_by_id(people.staff.id)
        case_repo.archive_case(case_repo.get_case(case_id), admin)
        archived = case_repo.get_case(case_id)
        for action in (lambda: case_repo.change_status(archived, staff, "In Progress"),
                       lambda: case_repo.add_note(archived, staff, "note"),
                       lambda: case_repo.add_message(archived, staff, "msg"),
                       lambda: case_repo.assign_case(archived, people.other_staff.id, admin),
                       lambda: case_repo.archive_case(archived, admin)):
            with pytest.raises(case_repo.CaseRuleError):
                action()
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.archive_case(None, admin)


def test_ut07_only_closed_cases_can_be_archived(app, people, make_case):
    case_id = make_case(people.student, assign_to=people.staff, status="In Progress")
    with app.app_context():
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.archive_case(case_repo.get_case(case_id), user_repo.get_by_id(people.admin.id))


def test_ut07_student_reply_rules(app, people, make_case):
    awaiting = make_case(people.student, assign_to=people.staff, status="Awaiting Student")
    closed = make_case(people.student, assign_to=people.staff, status="Closed")
    with app.app_context():
        student = user_repo.get_by_id(people.student.id)
        assert case_repo.student_reply(case_repo.get_case(awaiting), student, "Here is the info") is True
        assert case_repo.get_case(awaiting)["status"] == "In Progress"
        assert case_repo.student_reply(case_repo.get_case(awaiting), student, "One more thing") is False
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.student_reply(case_repo.get_case(closed), student, "Can I reopen?")


def test_ut07_assignment_rules(app, people, make_case, make_user):
    case_id = make_case(people.student)
    with app.app_context():
        admin = user_repo.get_by_id(people.admin.id)
        # Only active support staff can receive a case.
        for bad_id in (people.student.id, people.admin.id, 9999):
            with pytest.raises(case_repo.CaseRuleError):
                case_repo.assign_case(case_repo.get_case(case_id), bad_id, admin)
        inactive = make_user(ROLE_STAFF)
        user_repo.set_active(inactive.id, False)
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.assign_case(case_repo.get_case(case_id), inactive.id, admin)
        case_repo.assign_case(case_repo.get_case(case_id), people.staff.id, admin)
        with pytest.raises(case_repo.CaseRuleError):
            case_repo.assign_case(case_repo.get_case(case_id), people.staff.id, admin)
