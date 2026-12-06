# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""User entity and identity repository (identity.db).

Every SQL statement uses `?` or `:name` placeholders, as taught in the
module, so user input is always sent to SQLite as data and never as part of
the SQL text (SQL injection prevention).
"""

import json
from datetime import timedelta

from flask_login import UserMixin

from ..constants import ROLE_ADMIN, ROLE_LABELS, ROLE_STAFF, ROLE_STUDENT, ROLES
from ..db import get_identity_db, transaction
from ..utils import now_iso, parse_iso, to_iso, utc_now


class User(UserMixin):
    """A logged-in person. Built from one row of the users table."""

    def __init__(self, row):
        self.id = row["id"]
        self.email = row["email"]
        self.full_name = row["full_name"]
        self.role = row["role"]
        self.student_number = row["student_number"]
        self.course = row["course"]
        self.password_hash = row["password_hash"]
        self._active = bool(row["is_active"])
        self.failed_login_count = row["failed_login_count"]
        self.locked_until = row["locked_until"]
        self.session_version = row["session_version"]
        self.must_change_password = bool(row["must_change_password"])
        self.privacy_accepted_at = row["privacy_accepted_at"]
        self.created_at = row["created_at"]
        self.updated_at = row["updated_at"]
        self.last_login_at = row["last_login_at"]
        self.password_changed_at = row["password_changed_at"]

    # Flask-Login stores this value in the session cookie. Adding the
    # session version means that when we raise the version (password, role
    # or status change), every old session stops matching and is rejected.
    def get_id(self):
        return f"{self.id}:{self.session_version}"

    @property
    def is_active(self):
        return self._active

    @property
    def is_student(self):
        return self.role == ROLE_STUDENT

    @property
    def is_staff(self):
        return self.role == ROLE_STAFF

    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    @property
    def role_label(self):
        return ROLE_LABELS.get(self.role, self.role)

    def is_locked(self, now=None):
        locked_until = parse_iso(self.locked_until)
        return locked_until is not None and locked_until > (now or utc_now())


def _row_to_user(row):
    return User(row) if row else None


def get_by_id(user_id):
    row = get_identity_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row)


def get_by_email(email):
    # The email column uses COLLATE NOCASE, so the match ignores case.
    row = get_identity_db().execute("SELECT * FROM users WHERE email = ?", ((email or "").strip(),)).fetchone()
    return _row_to_user(row)


def email_exists(email):
    return get_identity_db().execute(
        "SELECT 1 FROM users WHERE email = ?", ((email or "").strip(),)
    ).fetchone() is not None


def student_number_exists(student_number):
    return get_identity_db().execute(
        "SELECT 1 FROM users WHERE student_number = ?", (student_number,)
    ).fetchone() is not None


def load_user_from_session(session_token):
    """Flask-Login user_loader. Accepts "id:version" and checks both parts.

    Returns None (so the user is treated as logged out) when the token is
    malformed, the user no longer exists, the account was deactivated, or
    the session version is old.
    """
    try:
        user_id_text, version_text = str(session_token).split(":", 1)
        user_id, version = int(user_id_text), int(version_text)
    except (ValueError, TypeError):
        return None
    user = get_by_id(user_id)
    if user is None or user.session_version != version or not user.is_active:
        return None
    return user


def create_user(email, full_name, role, password_hash, student_number=None, course=None,
                must_change_password=False, privacy_accepted=False):
    """Insert a user and return the new id. Role is checked against the allow-list."""
    if role not in ROLES:
        raise ValueError("Invalid role")
    now = now_iso()
    conn = get_identity_db()
    with transaction(conn):
        cur = conn.execute(
            """INSERT INTO users (email, full_name, role, student_number, course, password_hash,
                                  must_change_password, privacy_accepted_at, created_at,
                                  updated_at, password_changed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (email.strip(), full_name.strip(), role, student_number, course, password_hash,
             1 if must_change_password else 0, now if privacy_accepted else None, now, now, now),
        )
    return cur.lastrowid


def record_failed_login(user_id, threshold, lock_minutes):
    """Add one failed attempt. Lock the account when the threshold is reached.

    Returns the lock expiry time (ISO string) if the account was locked now,
    otherwise None. The counter is reset when the lock starts, so after the
    lock ends the user gets a fresh set of attempts.
    """
    conn = get_identity_db()
    now = utc_now()
    with transaction(conn):
        conn.execute(
            "UPDATE users SET failed_login_count = failed_login_count + 1, updated_at = ? WHERE id = ?",
            (to_iso(now), user_id),
        )
        count = conn.execute("SELECT failed_login_count FROM users WHERE id = ?", (user_id,)).fetchone()[0]
        if count >= threshold:
            locked_until = to_iso(now + timedelta(minutes=lock_minutes))
            conn.execute(
                "UPDATE users SET locked_until = ?, failed_login_count = 0 WHERE id = ?",
                (locked_until, user_id),
            )
            return locked_until
    return None


def record_successful_login(user_id):
    now = now_iso()
    conn = get_identity_db()
    with transaction(conn):
        conn.execute(
            """UPDATE users SET failed_login_count = 0, locked_until = NULL,
                                last_login_at = ?, updated_at = ?
               WHERE id = ?""",
            (now, now, user_id),
        )


def update_password(user_id, new_hash, must_change=False):
    """Save a new hash and end every existing session of this user."""
    now = now_iso()
    conn = get_identity_db()
    with transaction(conn):
        conn.execute(
            """UPDATE users SET password_hash = ?, must_change_password = ?,
                                password_changed_at = ?, updated_at = ?,
                                session_version = session_version + 1,
                                failed_login_count = 0, locked_until = NULL
               WHERE id = ?""",
            (new_hash, 1 if must_change else 0, now, now, user_id),
        )


def set_role(user_id, role):
    if role not in ROLES:
        raise ValueError("Invalid role")
    conn = get_identity_db()
    with transaction(conn):
        conn.execute(
            """UPDATE users SET role = ?, updated_at = ?, session_version = session_version + 1
               WHERE id = ?""",
            (role, now_iso(), user_id),
        )


def set_active(user_id, active):
    conn = get_identity_db()
    with transaction(conn):
        conn.execute(
            """UPDATE users SET is_active = ?, updated_at = ?, session_version = session_version + 1
               WHERE id = ?""",
            (1 if active else 0, now_iso(), user_id),
        )


def unlock(user_id):
    conn = get_identity_db()
    with transaction(conn):
        conn.execute(
            "UPDATE users SET failed_login_count = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
            (now_iso(), user_id),
        )


def _like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


_COUNT_USERS_SQL = """
    SELECT COUNT(*) FROM users
    WHERE (:role IS NULL OR role = :role)
      AND (:search IS NULL OR email LIKE :search ESCAPE '\\'
           OR full_name LIKE :search ESCAPE '\\' OR student_number LIKE :search ESCAPE '\\')
"""

_LIST_USERS_SQL = """
    SELECT * FROM users
    WHERE (:role IS NULL OR role = :role)
      AND (:search IS NULL OR email LIKE :search ESCAPE '\\'
           OR full_name LIKE :search ESCAPE '\\' OR student_number LIKE :search ESCAPE '\\')
    ORDER BY role, full_name
    LIMIT :limit OFFSET :offset
"""


def list_users(role=None, search=None, page=1, per_page=25):
    params = {
        "role": role if role in ROLES else None,
        "search": _like_pattern(search) if search else None,
    }
    conn = get_identity_db()
    total = conn.execute(_COUNT_USERS_SQL, params).fetchone()[0]
    params.update({"limit": per_page, "offset": max(page - 1, 0) * per_page})
    rows = conn.execute(_LIST_USERS_SQL, params).fetchall()
    return [User(r) for r in rows], total


def list_active_staff():
    """Caseworkers who can receive new cases."""
    rows = get_identity_db().execute(
        "SELECT * FROM users WHERE role = ? AND is_active = 1 ORDER BY full_name", (ROLE_STAFF,)
    ).fetchall()
    return [User(r) for r in rows]


def count_active_admins():
    return get_identity_db().execute(
        "SELECT COUNT(*) FROM users WHERE role = ? AND is_active = 1", (ROLE_ADMIN,)
    ).fetchone()[0]


def count_by_role():
    rows = get_identity_db().execute(
        "SELECT role, COUNT(*) AS total FROM users WHERE is_active = 1 GROUP BY role"
    ).fetchall()
    counts = {role: 0 for role in ROLES}
    counts.update({r["role"]: r["total"] for r in rows})
    return counts


def count_locked():
    return get_identity_db().execute(
        "SELECT COUNT(*) FROM users WHERE locked_until IS NOT NULL AND locked_until > ?", (now_iso(),)
    ).fetchone()[0]


def get_users_by_ids(user_ids):
    """Fetch many users in one query and return {id: User}.

    The list of IDs is passed as ONE JSON parameter and expanded inside
    SQLite with json_each(). This keeps the SQL text fixed (no string
    building for the IN list) and avoids one query per row.
    """
    ids = sorted({int(i) for i in user_ids if i is not None})
    if not ids:
        return {}
    rows = get_identity_db().execute(
        "SELECT * FROM users WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(ids),)
    ).fetchall()
    return {r["id"]: User(r) for r in rows}
