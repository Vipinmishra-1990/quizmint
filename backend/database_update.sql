-- ----------------------------------------------------------------------------
-- QuizMint Question Bank Engine - schema migration
-- Run this against your existing quizmint_db once.
-- ----------------------------------------------------------------------------

-- Existing additions (kept for backward compatibility).
ALTER TABLE questions ADD COLUMN IF NOT EXISTS domain VARCHAR(120);
ALTER TABLE questions ADD COLUMN IF NOT EXISTS subtopic VARCHAR(150);
CREATE INDEX IF NOT EXISTS ix_questions_domain ON questions(domain);
CREATE INDEX IF NOT EXISTS ix_questions_subtopic ON questions(subtopic);

-- New: groups all rows from a single Excel upload batch.
ALTER TABLE questions ADD COLUMN IF NOT EXISTS upload_batch_id VARCHAR(64);
CREATE INDEX IF NOT EXISTS ix_questions_upload_batch_id ON questions(upload_batch_id);

-- RBAC workflow ownership and locking fields.
ALTER TABLE questions ALTER COLUMN status TYPE VARCHAR(40);
ALTER TABLE questions ADD COLUMN IF NOT EXISTS assigned_to VARCHAR(100);
ALTER TABLE questions ADD COLUMN IF NOT EXISTS final_approved_by VARCHAR(100);
ALTER TABLE questions ADD COLUMN IF NOT EXISTS is_locked BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX IF NOT EXISTS ix_questions_assigned_to ON questions(assigned_to);
CREATE INDEX IF NOT EXISTS ix_questions_is_locked ON questions(is_locked);

CREATE TABLE IF NOT EXISTS roles (
    id    SERIAL PRIMARY KEY,
    name  VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS permissions (
    id    SERIAL PRIMARY KEY,
    code  VARCHAR(100) UNIQUE,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    name  VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS role_permissions (
    id             SERIAL PRIMARY KEY,
    role_id        INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id  INTEGER NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    CONSTRAINT uq_role_permission UNIQUE(role_id, permission_id)
);

CREATE TABLE IF NOT EXISTS users (
    id             SERIAL PRIMARY KEY,
    name           VARCHAR(120) NOT NULL,
    full_name      VARCHAR(120),
    email          VARCHAR(180) NOT NULL UNIQUE,
    password_hash  VARCHAR(300) NOT NULL,
    role_id        INTEGER NOT NULL REFERENCES roles(id),
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    can_download   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE permissions ADD COLUMN IF NOT EXISTS code VARCHAR(100);
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE permissions ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name VARCHAR(120);
ALTER TABLE users ADD COLUMN IF NOT EXISTS can_download BOOLEAN NOT NULL DEFAULT TRUE;

CREATE TABLE IF NOT EXISTS question_assignments (
    id           SERIAL PRIMARY KEY,
    question_id  INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    assigned_by  VARCHAR(100) NOT NULL,
    assigned_to  VARCHAR(100) NOT NULL,
    assigned_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status       VARCHAR(30) NOT NULL DEFAULT 'Active'
);

CREATE TABLE IF NOT EXISTS question_reviews (
    id           SERIAL PRIMARY KEY,
    question_id  INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    reviewer_id  VARCHAR(100) NOT NULL,
    action       VARCHAR(40) NOT NULL,
    comment      TEXT,
    reviewed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- New: download/export audit log.
CREATE TABLE IF NOT EXISTS downloads (
    id              SERIAL PRIMARY KEY,
    file_format     VARCHAR(10) NOT NULL,
    exported_by     VARCHAR(100),
    question_count  INTEGER NOT NULL DEFAULT 0,
    filters_json    TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_downloads_format     ON downloads(file_format);
CREATE INDEX IF NOT EXISTS ix_downloads_created_at ON downloads(created_at);

-- New: movement audit log for every question status change.
CREATE TABLE IF NOT EXISTS movement_logs (
    id           SERIAL PRIMARY KEY,
    question_id  INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    from_status  VARCHAR(30) NOT NULL,
    to_status    VARCHAR(30) NOT NULL,
    moved_by     VARCHAR(100),
    moved_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    comment      TEXT
);
CREATE INDEX IF NOT EXISTS ix_movement_logs_question_id  ON movement_logs(question_id);
CREATE INDEX IF NOT EXISTS ix_movement_logs_from_status  ON movement_logs(from_status);
CREATE INDEX IF NOT EXISTS ix_movement_logs_to_status    ON movement_logs(to_status);
CREATE INDEX IF NOT EXISTS ix_movement_logs_moved_at     ON movement_logs(moved_at);

CREATE TABLE IF NOT EXISTS audit_logs (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action       VARCHAR(100) NOT NULL,
    entity_type  VARCHAR(80) NOT NULL,
    entity_id    INTEGER,
    old_value    TEXT,
    new_value    TEXT,
    timestamp    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs(action);
CREATE INDEX IF NOT EXISTS ix_audit_logs_timestamp ON audit_logs(timestamp);

-- ----------------------------------------------------------------------------
-- Optional one-time migration for existing data.
--
-- The workflow changed:
--   OLD: Draft -> Submitted -> Approved/Rejected
--   NEW: Uploaded -> Draft -> Approved -> Submitted (final); Rejected branches off Draft
--
-- If you have rows that were in the old "Submitted" mid-state, move them back
-- to Draft so reviewers can Approve/Reject them under the new rules.
-- Approved rows keep their state and can now be moved to Submitted (final).
--
-- Uncomment to run:
--
-- UPDATE questions SET status = 'Draft' WHERE status = 'Submitted';
-- ----------------------------------------------------------------------------
