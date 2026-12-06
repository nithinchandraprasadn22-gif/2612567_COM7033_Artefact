# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Fixed values used across the application.

All roles, categories, statuses and audit action names are kept here as
allow-lists. Forms, database CHECK constraints and permission checks all
read from this one place, so a value that is not listed here can never be
accepted anywhere in the system (input validation by allow-list).
"""

# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------
ROLE_STUDENT = "student"
ROLE_STAFF = "staff"
ROLE_ADMIN = "admin"
ROLES = (ROLE_STUDENT, ROLE_STAFF, ROLE_ADMIN)

ROLE_LABELS = {
    ROLE_STUDENT: "Student",
    ROLE_STAFF: "Support Staff",
    ROLE_ADMIN: "Administrator",
}

# Staff and admin accounts can be switched between each other by an admin.
# Student accounts are never promoted, because a student and a caseworker
# are different people (separation of duties).
STAFF_ROLES = (ROLE_STAFF, ROLE_ADMIN)

# ---------------------------------------------------------------------------
# Support categories (from the client dataset)
# ---------------------------------------------------------------------------
CATEGORIES = (
    "Academic",
    "Financial",
    "Wellbeing",
    "Disability",
    "Accommodation",
    "Other",
)

# These categories show that the student may have a health condition or a
# disability. Under UK GDPR Article 9 this is special category data, so the
# user interface shows an extra privacy reminder for them.
SPECIAL_CATEGORY_CATEGORIES = ("Wellbeing", "Disability")

# ---------------------------------------------------------------------------
# Case statuses and the allowed workflow
# ---------------------------------------------------------------------------
STATUS_NEW = "New"
STATUS_IN_PROGRESS = "In Progress"
STATUS_AWAITING_STUDENT = "Awaiting Student"
STATUS_CLOSED = "Closed"
STATUSES = (STATUS_NEW, STATUS_IN_PROGRESS, STATUS_AWAITING_STUDENT, STATUS_CLOSED)

# Only these moves are allowed. "New" is only set when the case is created,
# so nobody can push a case back to New. A Closed case can be re-opened.
ALLOWED_TRANSITIONS = {
    STATUS_NEW: {STATUS_IN_PROGRESS, STATUS_AWAITING_STUDENT, STATUS_CLOSED},
    STATUS_IN_PROGRESS: {STATUS_AWAITING_STUDENT, STATUS_CLOSED},
    STATUS_AWAITING_STUDENT: {STATUS_IN_PROGRESS, STATUS_CLOSED},
    STATUS_CLOSED: {STATUS_IN_PROGRESS},
}

# ---------------------------------------------------------------------------
# Case history event types (stored in case_updates.event_type)
# ---------------------------------------------------------------------------
EVENT_CREATED = "created"
EVENT_STATUS_CHANGED = "status_changed"
EVENT_ASSIGNED = "assigned"
EVENT_MESSAGE = "message"
EVENT_ARCHIVED = "archived"
EVENT_TYPES = (EVENT_CREATED, EVENT_STATUS_CHANGED, EVENT_ASSIGNED, EVENT_MESSAGE, EVENT_ARCHIVED)

# ---------------------------------------------------------------------------
# Audit actions. Keeping them as constants avoids spelling mistakes that
# would make an event impossible to find during an investigation.
# ---------------------------------------------------------------------------
AUDIT_LOGIN_SUCCESS = "login_success"
AUDIT_LOGIN_FAILED = "login_failed"
AUDIT_ACCOUNT_LOCKED = "account_locked"
AUDIT_LOGOUT = "logout"
AUDIT_SESSION_EXPIRED = "session_expired"
AUDIT_REGISTER = "register"
# Bandit B105 flags the next two names because they contain "password".
# They are audit action labels, not secrets, so the finding is suppressed.
AUDIT_PASSWORD_CHANGED = "password_changed"  # nosec B105
AUDIT_CASE_CREATED = "case_created"
AUDIT_CASE_VIEWED = "case_viewed"
AUDIT_CASE_STATUS_CHANGED = "case_status_changed"
AUDIT_CASE_MESSAGE_ADDED = "case_message_added"
AUDIT_CASE_ASSIGNED = "case_assigned"
AUDIT_CASE_ARCHIVED = "case_archived"
AUDIT_CASE_PURGED = "case_purged"
AUDIT_NOTE_ADDED = "internal_note_added"
AUDIT_USER_CREATED = "user_created"
AUDIT_ROLE_CHANGED = "role_changed"
AUDIT_USER_DEACTIVATED = "user_deactivated"
AUDIT_USER_ACTIVATED = "user_activated"
AUDIT_ACCOUNT_UNLOCKED = "account_unlocked"
AUDIT_PASSWORD_RESET = "password_reset_by_admin"  # nosec B105
AUDIT_ACCESS_DENIED = "access_denied"
AUDIT_DATA_EXPORT = "data_export"
AUDIT_AUDIT_VERIFIED = "audit_verified"
AUDIT_KEY_ROTATED = "encryption_key_rotated"

AUDIT_ACTIONS = (
    AUDIT_LOGIN_SUCCESS, AUDIT_LOGIN_FAILED, AUDIT_ACCOUNT_LOCKED, AUDIT_LOGOUT,
    AUDIT_SESSION_EXPIRED, AUDIT_REGISTER, AUDIT_PASSWORD_CHANGED,
    AUDIT_CASE_CREATED, AUDIT_CASE_VIEWED, AUDIT_CASE_STATUS_CHANGED,
    AUDIT_CASE_MESSAGE_ADDED, AUDIT_CASE_ASSIGNED, AUDIT_CASE_ARCHIVED,
    AUDIT_CASE_PURGED, AUDIT_NOTE_ADDED, AUDIT_USER_CREATED, AUDIT_ROLE_CHANGED,
    AUDIT_USER_DEACTIVATED, AUDIT_USER_ACTIVATED, AUDIT_ACCOUNT_UNLOCKED,
    AUDIT_PASSWORD_RESET, AUDIT_ACCESS_DENIED, AUDIT_DATA_EXPORT,
    AUDIT_AUDIT_VERIFIED, AUDIT_KEY_ROTATED,
)

OUTCOME_SUCCESS = "success"
OUTCOME_FAILURE = "failure"
OUTCOME_DENIED = "denied"
OUTCOMES = (OUTCOME_SUCCESS, OUTCOME_FAILURE, OUTCOME_DENIED)
