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
