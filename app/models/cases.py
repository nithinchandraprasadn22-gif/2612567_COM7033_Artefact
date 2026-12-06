# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Case repository (cases.db) and case business rules.

Rules kept here, close to the data:
- free text (subject, description, messages, notes) is encrypted before it
  is written and decrypted only when a permitted page needs it
- only the allowed status transitions are accepted
- archived cases are read-only; only Closed cases can be archived
- the owner, timestamps and reference are always set by the server

All SQL uses bound parameters. Filters use fixed SQL with optional
parameters (":status IS NULL OR status = :status"), so the SQL text never
changes with user input.
"""

import secrets

from ..constants import (ALLOWED_TRANSITIONS, CATEGORIES, EVENT_ARCHIVED,
                         EVENT_ASSIGNED, EVENT_CREATED, EVENT_MESSAGE,
                         EVENT_STATUS_CHANGED, ROLE_STAFF, STATUS_AWAITING_STUDENT,
                         STATUS_CLOSED, STATUS_IN_PROGRESS, STATUS_NEW, STATUSES)
from ..db import get_cases_db, transaction
from ..security.crypto import decrypt_text, encrypt_text
from ..utils import now_iso, utc_now
from . import users as user_repo


class CaseRuleError(Exception):
    """A business rule was broken. The message is safe to show to the user."""


# ---------------------------------------------------------------------------
# Creating and reading cases
# ---------------------------------------------------------------------------

def make_reference(case_id, year):
    """Human friendly reference, for example SSC-2026-00012."""
    return f"SSC-{year}-{case_id:05d}"


def create_case(student_user_id, category, subject, description):
    """Store a new support request and its first history entry.

    Returns (case_id, reference). The student id comes from the logged-in
    session in the route, never from the form.
    """
    if category not in CATEGORIES:
        raise CaseRuleError("Please choose a valid category.")
    now = now_iso()
    conn = get_cases_db()
    with transaction(conn):
        # The reference needs the new row id, so insert a unique temporary
        # value first and replace it inside the same transaction.
        temp_ref = "PENDING-" + secrets.token_hex(8)
        cur = conn.execute(
            """INSERT INTO cases (reference, student_user_id, category, subject_enc, description_enc,
                                  status, consent_at, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (temp_ref, student_user_id, category, encrypt_text(subject), encrypt_text(description),
             STATUS_NEW, now, now, now),
        )
        case_id = cur.lastrowid
        reference = make_reference(case_id, utc_now().year)
        conn.execute("UPDATE cases SET reference = ? WHERE id = ?", (reference, case_id))
        conn.execute(
            """INSERT INTO case_updates (case_id, actor_user_id, actor_role, event_type, new_value,
                                         visible_to_student, created_at)
               VALUES (?, ?, 'student', ?, ?, 1, ?)""",
            (case_id, student_user_id, EVENT_CREATED, STATUS_NEW, now),
        )
    return case_id, reference


def get_case(case_id):
    return get_cases_db().execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()


def decrypt_case(row, include_description=True):
    """Turn a database row into a dict for templates, decrypting text fields."""
    if row is None:
        return None
    case = dict(row)
    case["subject"] = decrypt_text(row["subject_enc"])
    case["description"] = decrypt_text(row["description_enc"]) if include_description else None
    case.pop("subject_enc", None)
    case.pop("description_enc", None)
    return case


def list_cases_for_student(student_user_id):
    rows = get_cases_db().execute(
        "SELECT * FROM cases WHERE student_user_id = ? ORDER BY created_at DESC, id DESC",
        (student_user_id,),
    ).fetchall()
    return [decrypt_case(r, include_description=False) for r in rows]


def list_cases_for_staff(staff_user_id, status=None):
    rows = get_cases_db().execute(
        """SELECT * FROM cases
           WHERE assigned_staff_id = :staff AND is_archived = 0
             AND (:status IS NULL OR status = :status)
           ORDER BY CASE status WHEN 'New' THEN 0 WHEN 'In Progress' THEN 1
                                WHEN 'Awaiting Student' THEN 2 ELSE 3 END,
                    updated_at DESC""",
        {"staff": staff_user_id, "status": status if status in STATUSES else None},
    ).fetchall()
    return [decrypt_case(r, include_description=False) for r in rows]


def count_by_status(staff_user_id=None):
    """Active (not archived) cases per status, for one caseworker or for all."""
    rows = get_cases_db().execute(
        """SELECT status, COUNT(*) AS total FROM cases
           WHERE is_archived = 0 AND (:staff IS NULL OR assigned_staff_id = :staff)
           GROUP BY status""",
        {"staff": staff_user_id},
    ).fetchall()
    counts = {status: 0 for status in STATUSES}
    counts.update({r["status"]: r["total"] for r in rows})
    return counts


def count_unassigned():
    return get_cases_db().execute(
        "SELECT COUNT(*) FROM cases WHERE assigned_staff_id IS NULL AND is_archived = 0"
    ).fetchone()[0]


def count_archived():
    return get_cases_db().execute("SELECT COUNT(*) FROM cases WHERE is_archived = 1").fetchone()[0]


def count_open_for_staff(staff_user_id):
    return get_cases_db().execute(
        "SELECT COUNT(*) FROM cases WHERE assigned_staff_id = ? AND is_archived = 0 AND status <> ?",
        (staff_user_id, STATUS_CLOSED),
    ).fetchone()[0]


def _like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# Filter parameters:
#   :status / :category  an allowed value, or NULL for any
#   :assigned            a staff user id, or NULL for any
#   :unassigned          1 to show only unassigned cases, else NULL
#   :archived            0 (active), 1 (archived) or NULL (all)
#   :reference           LIKE pattern for the reference, or NULL
_ADMIN_COUNT_SQL = """
    SELECT COUNT(*) FROM cases
    WHERE (:status IS NULL OR status = :status)
      AND (:category IS NULL OR category = :category)
      AND (:assigned IS NULL OR assigned_staff_id = :assigned)
      AND (:unassigned IS NULL OR assigned_staff_id IS NULL)
      AND (:archived IS NULL OR is_archived = :archived)
      AND (:reference IS NULL OR reference LIKE :reference ESCAPE '\\')
"""

_ADMIN_LIST_SQL = """
    SELECT * FROM cases
    WHERE (:status IS NULL OR status = :status)
      AND (:category IS NULL OR category = :category)
      AND (:assigned IS NULL OR assigned_staff_id = :assigned)
      AND (:unassigned IS NULL OR assigned_staff_id IS NULL)
      AND (:archived IS NULL OR is_archived = :archived)
      AND (:reference IS NULL OR reference LIKE :reference ESCAPE '\\')
    ORDER BY created_at DESC, id DESC
    LIMIT :limit OFFSET :offset
"""


def list_cases_admin(status=None, category=None, assigned=None, archived="active",
                     reference=None, page=1, per_page=20):
    """Filtered, paginated case list for administrators. Returns (cases, total)."""
    params = {
        "status": status if status in STATUSES else None,
        "category": category if category in CATEGORIES else None,
        "assigned": assigned if isinstance(assigned, int) else None,
        "unassigned": 1 if assigned == "unassigned" else None,
        "archived": {"active": 0, "archived": 1}.get(archived),
        "reference": _like_pattern(reference) if reference else None,
    }
    conn = get_cases_db()
    total = conn.execute(_ADMIN_COUNT_SQL, params).fetchone()[0]
    params.update({"limit": per_page, "offset": max(page - 1, 0) * per_page})
    rows = conn.execute(_ADMIN_LIST_SQL, params).fetchall()
    return [decrypt_case(r, include_description=False) for r in rows], total


# ---------------------------------------------------------------------------
# History (timeline) and internal notes
# ---------------------------------------------------------------------------

def _insert_update(conn, case_id, actor_id, actor_role, event_type, old_value=None,
                   new_value=None, message=None, visible=True, when=None):
    conn.execute(
        """INSERT INTO case_updates (case_id, actor_user_id, actor_role, event_type, old_value,
                                     new_value, message_enc, visible_to_student, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (case_id, actor_id, actor_role, event_type, old_value, new_value,
         encrypt_text(message) if message else None, 1 if visible else 0, when or now_iso()),
    )


def get_timeline(case_id, student_view):
    """Case history ready for display.

    For a student only rows marked visible_to_student are loaded. Internal
    notes are in a different table and are never part of this list.
    """
    rows = get_cases_db().execute(
        """SELECT * FROM case_updates
           WHERE case_id = :case_id AND (:student_view = 0 OR visible_to_student = 1)
           ORDER BY created_at ASC, id ASC""",
        {"case_id": case_id, "student_view": 1 if student_view else 0},
    ).fetchall()
    people = user_repo.get_users_by_ids(
        [r["actor_user_id"] for r in rows]
        + [int(r["new_value"]) for r in rows if r["event_type"] == EVENT_ASSIGNED and r["new_value"]]
    )
    timeline = []
    for r in rows:
        actor = people.get(r["actor_user_id"])
        item = {
            "event_type": r["event_type"],
            "actor_name": actor.full_name if actor else "System",
            "actor_role": r["actor_role"],
            "old_value": r["old_value"],
            "new_value": r["new_value"],
            "message": decrypt_text(r["message_enc"]) if r["message_enc"] else None,
            "created_at": r["created_at"],
        }
        if r["event_type"] == EVENT_ASSIGNED and r["new_value"]:
            assignee = people.get(int(r["new_value"]))
            item["assignee_name"] = assignee.full_name if assignee else "a caseworker"
        timeline.append(item)
    return timeline


def get_notes(case_id):
    """Internal staff notes. Only staff and admin routes call this."""
    rows = get_cases_db().execute(
        "SELECT * FROM internal_notes WHERE case_id = ? ORDER BY created_at DESC, id DESC", (case_id,)
    ).fetchall()
    authors = user_repo.get_users_by_ids([r["author_user_id"] for r in rows])
    return [
        {
            "author_name": authors[r["author_user_id"]].full_name if r["author_user_id"] in authors else "Unknown",
            "note": decrypt_text(r["note_enc"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Changing cases
# ---------------------------------------------------------------------------

def _ensure_editable(case):
    if case is None:
        raise CaseRuleError("This case does not exist.")
    if case["is_archived"]:
        raise CaseRuleError("This case is archived and can no longer be changed.")


def change_status(case, actor, new_status, message=None):
    """Move a case to a new status (staff or admin), optionally with a
    message for the student. Returns the old status."""
    _ensure_editable(case)
    old_status = case["status"]
    if new_status not in STATUSES:
        raise CaseRuleError("Please choose a valid status.")
    if new_status == old_status:
        if not message:
            raise CaseRuleError("The case already has this status. Add a message or choose a different status.")
        add_message(case, actor, message)
        return old_status
    if new_status not in ALLOWED_TRANSITIONS[old_status]:
        raise CaseRuleError(f"A case cannot move from {old_status} to {new_status}.")

    now = now_iso()
    conn = get_cases_db()
    with transaction(conn):
        conn.execute(
            "UPDATE cases SET status = ?, updated_at = ?, closed_at = ? WHERE id = ?",
            (new_status, now, now if new_status == STATUS_CLOSED else None, case["id"]),
        )
        _insert_update(conn, case["id"], actor.id, actor.role, EVENT_STATUS_CHANGED,
                       old_value=old_status, new_value=new_status, message=message, when=now)
    return old_status


def add_message(case, actor, message):
    """A message that the student can see (from staff, admin or the student)."""
    _ensure_editable(case)
    now = now_iso()
    conn = get_cases_db()
    with transaction(conn):
        conn.execute("UPDATE cases SET updated_at = ? WHERE id = ?", (now, case["id"]))
        _insert_update(conn, case["id"], actor.id, actor.role, EVENT_MESSAGE, message=message, when=now)


def student_reply(case, student, message):
    """The student adds information. If the team was waiting for the
    student, the case goes back to In Progress automatically.
    Returns True if the status changed."""
    _ensure_editable(case)
    if case["status"] == STATUS_CLOSED:
        raise CaseRuleError("This case is closed. Please submit a new request if you need more help.")
    now = now_iso()
    conn = get_cases_db()
    status_changed = case["status"] == STATUS_AWAITING_STUDENT
    with transaction(conn):
        _insert_update(conn, case["id"], student.id, student.role, EVENT_MESSAGE, message=message, when=now)
        if status_changed:
            conn.execute("UPDATE cases SET status = ?, updated_at = ? WHERE id = ?",
                         (STATUS_IN_PROGRESS, now, case["id"]))
            _insert_update(conn, case["id"], student.id, student.role, EVENT_STATUS_CHANGED,
                           old_value=STATUS_AWAITING_STUDENT, new_value=STATUS_IN_PROGRESS, when=now)
        else:
            conn.execute("UPDATE cases SET updated_at = ? WHERE id = ?", (now, case["id"]))
    return status_changed


def add_note(case, author, note):
    """Internal staff note (encrypted, never shown to students)."""
    _ensure_editable(case)
    now = now_iso()
    conn = get_cases_db()
    with transaction(conn):
        conn.execute(
            "INSERT INTO internal_notes (case_id, author_user_id, note_enc, created_at) VALUES (?, ?, ?, ?)",
            (case["id"], author.id, encrypt_text(note), now),
        )
        conn.execute("UPDATE cases SET updated_at = ? WHERE id = ?", (now, case["id"]))


def assign_case(case, staff_user_id, admin):
    """Give a case to an active caseworker. The staff id is checked here
    because SQLite cannot enforce a foreign key across database files."""
    _ensure_editable(case)
    staff = user_repo.get_by_id(staff_user_id)
    if staff is None or staff.role != ROLE_STAFF or not staff.is_active:
        raise CaseRuleError("Please choose an active member of the support staff.")
    if case["assigned_staff_id"] == staff.id:
        raise CaseRuleError(f"This case is already assigned to {staff.full_name}.")
    now = now_iso()
    conn = get_cases_db()
    with transaction(conn):
        conn.execute("UPDATE cases SET assigned_staff_id = ?, updated_at = ? WHERE id = ?",
                     (staff.id, now, case["id"]))
        _insert_update(conn, case["id"], admin.id, admin.role, EVENT_ASSIGNED,
                       old_value=None if case["assigned_staff_id"] is None else str(case["assigned_staff_id"]),
                       new_value=str(staff.id), when=now)
    return staff


def archive_case(case, admin):
    _ensure_editable(case)
    if case["status"] != STATUS_CLOSED:
        raise CaseRuleError("Only closed cases can be archived. Close the case first.")
    now = now_iso()
    conn = get_cases_db()
    with transaction(conn):
        conn.execute(
            "UPDATE cases SET is_archived = 1, archived_at = ?, archived_by = ?, updated_at = ? WHERE id = ?",
            (now, admin.id, now, case["id"]),
        )
        _insert_update(conn, case["id"], admin.id, admin.role, EVENT_ARCHIVED, when=now)


# ---------------------------------------------------------------------------
# Data protection support: export, retention and key rotation
# ---------------------------------------------------------------------------

def export_for_student(student_user_id):
    """Everything held about a student's cases, for a subject access
    request (UK GDPR Article 15). Internal notes are excluded because they
    are staff working notes; a formal request for them goes through the
    Data Protection Officer."""
    exported = []
    for case in list_cases_for_student(student_user_id):
        full = decrypt_case(get_case(case["id"]))
        assignee = user_repo.get_by_id(full["assigned_staff_id"]) if full["assigned_staff_id"] else None
        exported.append({
            "reference": full["reference"],
            "category": full["category"],
            "subject": full["subject"],
            "description": full["description"],
            "status": full["status"],
            "submitted_at": full["created_at"],
            "last_updated_at": full["updated_at"],
            "consent_given_at": full["consent_at"],
            "assigned_caseworker": assignee.full_name if assignee else None,
            "archived": bool(full["is_archived"]),
            "history": [
                {k: item.get(k) for k in ("created_at", "event_type", "old_value", "new_value", "message", "actor_name")}
                for item in get_timeline(full["id"], student_view=True)
            ],
        })
    return exported


def purge_archived_before(cutoff_iso):
    """Delete cases archived at or before the cutoff (storage limitation).
    History and notes go with them (ON DELETE CASCADE). Returns the list of
    (id, reference) removed so each can be audited.

    "At or before" matters because stored times have one-second precision:
    with --days 0 a case archived in the same second must still be removed."""
    conn = get_cases_db()
    rows = conn.execute(
        "SELECT id, reference FROM cases WHERE is_archived = 1 AND archived_at <= ?", (cutoff_iso,)
    ).fetchall()
    with transaction(conn):
        for r in rows:
            conn.execute("DELETE FROM cases WHERE id = ?", (r["id"],))
    return [(r["id"], r["reference"]) for r in rows]


def rotate_encryption(cipher):
    """Re-encrypt every encrypted column with the primary key. Returns the
    number of values rewritten. Runs in one transaction: all or nothing."""
    conn = get_cases_db()
    count = 0
    with transaction(conn):
        for select_sql, update_sql in _ROTATION_STATEMENTS:
            for row in conn.execute(select_sql).fetchall():
                conn.execute(update_sql, (cipher.rotate(row["v"]), row["id"]))
                count += 1
    return count


# Fixed statements for every encrypted column (no table or column name is
# ever built from input).
_ROTATION_STATEMENTS = (
    ("SELECT id, subject_enc AS v FROM cases",
     "UPDATE cases SET subject_enc = ? WHERE id = ?"),
    ("SELECT id, description_enc AS v FROM cases",
     "UPDATE cases SET description_enc = ? WHERE id = ?"),
    ("SELECT id, message_enc AS v FROM case_updates WHERE message_enc IS NOT NULL",
     "UPDATE case_updates SET message_enc = ? WHERE id = ?"),
    ("SELECT id, note_enc AS v FROM internal_notes",
     "UPDATE internal_notes SET note_enc = ? WHERE id = ?"),
)
