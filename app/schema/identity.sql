-- NENAVATH NITHIN CHANDRA PRASAD
-- STUDENT ID-2612567
-- identity.db: user accounts, roles and credentials only.
-- Kept apart from case data so that a bug in case handling cannot read
-- password hashes (data segregation, least privilege).

CREATE TABLE IF NOT EXISTS users (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    email                 TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    full_name             TEXT    NOT NULL,
    role                  TEXT    NOT NULL CHECK (role IN ('student', 'staff', 'admin')),
    -- Student ID and course are only needed for students (data minimisation).
    student_number        TEXT    UNIQUE,
    course                TEXT,
    password_hash         TEXT    NOT NULL,
    is_active             INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    failed_login_count    INTEGER NOT NULL DEFAULT 0 CHECK (failed_login_count >= 0),
    locked_until          TEXT,
    -- Raised whenever the password, role or status changes. Old sessions
    -- carry the old number, so they stop working at once.
    session_version       INTEGER NOT NULL DEFAULT 1,
    must_change_password  INTEGER NOT NULL DEFAULT 0 CHECK (must_change_password IN (0, 1)),
    privacy_accepted_at   TEXT,
    created_at            TEXT    NOT NULL,
    updated_at            TEXT    NOT NULL,
    last_login_at         TEXT,
    password_changed_at   TEXT    NOT NULL,
    -- A student account must always carry a Student ID and a course.
    CHECK (role <> 'student' OR (student_number IS NOT NULL AND course IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_users_role ON users (role, is_active);
