# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Unit tests for object-level permission checks (UT-09)."""

from types import SimpleNamespace

from app.security.permissions import can_manage_case, can_view_case


def user(role, user_id, authenticated=True):
    return SimpleNamespace(role=role, id=user_id, is_authenticated=authenticated)


CASE = {"student_user_id": 10, "assigned_staff_id": 20, "is_archived": 0}
ARCHIVED = dict(CASE, is_archived=1)


def test_ut09_view_matrix():
    """UT-09: owner student, assigned staff and any admin can view; nobody else."""
    assert can_view_case(user("student", 10), CASE)
    assert not can_view_case(user("student", 11), CASE)
    assert can_view_case(user("staff", 20), CASE)
    assert not can_view_case(user("staff", 21), CASE)
    assert can_view_case(user("admin", 99), CASE)


def test_ut09_deny_by_default():
    assert not can_view_case(user("auditor", 10), CASE)          # unknown role
    assert not can_view_case(user("admin", 1, authenticated=False), CASE)
    assert not can_view_case(None, CASE)
    assert not can_view_case(user("admin", 1), None)


def test_ut09_manage_matrix():
    """UT-09: students never manage; staff only when assigned; archived is read-only."""
    assert not can_manage_case(user("student", 10), CASE)
    assert can_manage_case(user("staff", 20), CASE)
    assert not can_manage_case(user("staff", 21), CASE)
    assert can_manage_case(user("admin", 1), CASE)
    assert not can_manage_case(user("admin", 1), ARCHIVED)
    assert not can_manage_case(user("staff", 20), ARCHIVED)
    assert not can_manage_case(user("admin", 1), None)
