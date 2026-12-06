-- NENAVATH NITHIN CHANDRA PRASAD
-- STUDENT ID-2612567
-- cases.db: support cases, their history and internal staff notes.
-- Free text columns end in _enc and hold Fernet tokens, never plain text.

CREATE TABLE IF NOT EXISTS cases (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    reference          TEXT    NOT NULL UNIQUE,
    -- Points to identity.users.id. SQLite cannot enforce a foreign key across
    -- two database files, so the application sets it from the logged-in user.
    student_user_id    INTEGER NOT NULL,
    category           TEXT    NOT NULL CHECK (category IN
                         ('Academic', 'Financial', 'Wellbeing', 'Disability', 'Accommodation', 'Other')),
    subject_enc        TEXT    NOT NULL,
    description_enc    TEXT    NOT NULL,
    status             TEXT    NOT NULL DEFAULT 'New' CHECK (status IN
                         ('New', 'In Progress', 'Awaiting Student', 'Closed')),
    assigned_staff_id  INTEGER,
    consent_at         TEXT    NOT NULL,
    created_at         TEXT    NOT NULL,
    updated_at         TEXT    NOT NULL,
    closed_at          TEXT,
    is_archived        INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    archived_at        TEXT,
    archived_by        INTEGER,
    -- Business rule enforced by the database as well: only closed cases
    -- can be archived.
    CHECK (is_archived = 0 OR status = 'Closed')
);

CREATE INDEX IF NOT EXISTS idx_cases_student  ON cases (student_user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_cases_assigned ON cases (assigned_staff_id, is_archived, status);
CREATE INDEX IF NOT EXISTS idx_cases_status   ON cases (is_archived, status);

-- Case history (timeline). Rows are only ever added, never edited.
CREATE TABLE IF NOT EXISTS case_updates (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id             INTEGER NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    actor_user_id       INTEGER NOT NULL,
    actor_role          TEXT    NOT NULL CHECK (actor_role IN ('student', 'staff', 'admin', 'system')),
    event_type          TEXT    NOT NULL CHECK (event_type IN
                          ('created', 'status_changed', 'assigned', 'message', 'archived')),
    old_value           TEXT,
    new_value           TEXT,
    message_enc         TEXT,
    visible_to_student  INTEGER NOT NULL DEFAULT 1 CHECK (visible_to_student IN (0, 1)),
    created_at          TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_updates_case ON case_updates (case_id, created_at);

-- Internal staff notes live in their own table. Student pages never query
-- this table at all, so a template mistake cannot leak a note.
CREATE TABLE IF NOT EXISTS internal_notes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id         INTEGER NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    author_user_id  INTEGER NOT NULL,
    note_enc        TEXT    NOT NULL,
    created_at      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_notes_case ON internal_notes (case_id, created_at);
