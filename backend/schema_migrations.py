"""
schema_migrations.py
--------------------
Lightweight PostgreSQL migrations for installations that already had the
original QuizMint tables before SQLAlchemy models gained RBAC fields.
"""

from sqlalchemy import text


QUESTION_COLUMN_SQL = [
    "ALTER TABLE questions ADD COLUMN IF NOT EXISTS assigned_to VARCHAR(100)",
    "ALTER TABLE questions ADD COLUMN IF NOT EXISTS final_approved_by VARCHAR(100)",
    "ALTER TABLE questions ADD COLUMN IF NOT EXISTS is_locked BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE questions ALTER COLUMN status TYPE VARCHAR(40)",
    "CREATE INDEX IF NOT EXISTS ix_questions_assigned_to ON questions(assigned_to)",
    "CREATE INDEX IF NOT EXISTS ix_questions_is_locked ON questions(is_locked)",
]

RBAC_COLUMN_SQL = [
    "ALTER TABLE roles ADD COLUMN IF NOT EXISTS name VARCHAR(60)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_roles_name_unique ON roles(name)",
    "ALTER TABLE permissions ADD COLUMN IF NOT EXISTS name VARCHAR(100)",
    "ALTER TABLE permissions ADD COLUMN IF NOT EXISTS code VARCHAR(100)",
    "ALTER TABLE permissions ADD COLUMN IF NOT EXISTS description TEXT",
    "ALTER TABLE permissions ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_permissions_name_unique ON permissions(name)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_permissions_code_unique ON permissions(code)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS name VARCHAR(120)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name VARCHAR(120)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(180)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR(300)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS role_id INTEGER REFERENCES roles(id)",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS can_download BOOLEAN NOT NULL DEFAULT TRUE",
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email_unique ON users(email)",
    "ALTER TABLE role_permissions ADD COLUMN IF NOT EXISTS role_id INTEGER REFERENCES roles(id) ON DELETE CASCADE",
    "ALTER TABLE role_permissions ADD COLUMN IF NOT EXISTS permission_id INTEGER REFERENCES permissions(id) ON DELETE CASCADE",
]


def ensure_schema(engine) -> None:
    with engine.begin() as connection:
        for statement in QUESTION_COLUMN_SQL:
            connection.execute(text(statement))
        for statement in RBAC_COLUMN_SQL:
            connection.execute(text(statement))
