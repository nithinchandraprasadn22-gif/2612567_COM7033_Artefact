-- NENAVATH NITHIN CHANDRA PRASAD
-- STUDENT ID-2612567
-- audit.db: append-only, tamper-evident audit trail.
-- Each row stores the hash of the row before it (prev_hash) and its own
-- HMAC-SHA256 (entry_hash). Changing or removing any row breaks the chain.

CREATE TABLE IF NOT EXISTS audit_log (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at    TEXT    NOT NULL,
    actor_user_id  INTEGER,
    actor_email    TEXT,
    actor_role     TEXT,
    action         TEXT    NOT NULL,
    target_type    TEXT,
    target_id      TEXT,
    outcome        TEXT    NOT NULL CHECK (outcome IN ('success', 'failure', 'denied')),
    ip_address     TEXT,
    -- JSON with IDs and field names only. Never case text or passwords.
    details        TEXT,
    prev_hash      TEXT    NOT NULL,
    entry_hash     TEXT    NOT NULL UNIQUE
);

CREATE INDEX IF NOT EXISTS idx_audit_time   ON audit_log (occurred_at);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log (action, outcome);
CREATE INDEX IF NOT EXISTS idx_audit_actor  ON audit_log (actor_user_id);

-- The application can only INSERT. These triggers stop any UPDATE or DELETE,
-- even if a bug or an attacker tries it through the application connection.
CREATE TRIGGER IF NOT EXISTS audit_log_block_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER IF NOT EXISTS audit_log_block_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;
