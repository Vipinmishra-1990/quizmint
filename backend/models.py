"""
models.py
---------
SQLAlchemy ORM models for QuizMint.

Tables
------
- questions     : the question bank (status drives the workflow)
- downloads     : audit log of every Excel/PDF export
- movement_logs : audit log of every status movement

Workflow rule
-------------
Uploaded, Draft, Submitted, Approved, and Rejected are not separate tables.
A question moves between lists by updating only the `status` column.
"""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database import Base


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(60), nullable=False, unique=True, index=True)

    users = relationship("User", back_populates="role")


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(100), nullable=True, unique=True, index=True)
    description = Column(Text, nullable=True)
    name = Column(String(100), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)

    id = Column(Integer, primary_key=True, index=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    full_name = Column(String(120), nullable=True)
    email = Column(String(180), nullable=False, unique=True, index=True)
    password_hash = Column(String(300), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, index=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    can_download = Column(Boolean, nullable=True, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    role = relationship("Role", back_populates="users")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)

    question_text = Column(Text, nullable=False)
    case_text = Column(Text, nullable=True)
    image_url = Column(Text, nullable=True)

    option_a = Column(Text, nullable=True)
    option_b = Column(Text, nullable=True)
    option_c = Column(Text, nullable=True)
    option_d = Column(Text, nullable=True)
    option_e = Column(Text, nullable=True)

    correct_answer = Column(String(250), nullable=True)
    correct_answers = Column(String(250), nullable=True)

    explanation = Column(Text, nullable=True)

    domain = Column(String(120), nullable=True, index=True)
    subject = Column(String(100), nullable=True, index=True)
    topic = Column(String(150), nullable=True, index=True)
    subtopic = Column(String(150), nullable=True, index=True)
    difficulty = Column(String(20), nullable=True, index=True)
    question_type = Column(String(40), nullable=False, index=True)
    class_level = Column(String(50), nullable=True, index=True)
    skill = Column(String(100), nullable=True, index=True)
    tags = Column(String(300), nullable=True)

    # Workflow status. Default is "Uploaded" so Excel rows land in Upload Review.
    # Manual creates (POST /questions) override this to "Draft" in the route.
    status = Column(String(40), nullable=False, default="Uploaded", index=True)

    # Groups all rows from one Excel upload. NULL for manually-created questions.
    upload_batch_id = Column(String(64), nullable=True, index=True)

    created_by = Column(String(100), nullable=True)
    assigned_to = Column(String(100), nullable=True, index=True)
    reviewed_by = Column(String(100), nullable=True)
    final_approved_by = Column(String(100), nullable=True)
    is_locked = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class QuestionAssignment(Base):
    __tablename__ = "question_assignments"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by = Column(String(100), nullable=False, index=True)
    assigned_to = Column(String(100), nullable=False, index=True)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    status = Column(String(30), nullable=False, default="Active", index=True)


class QuestionReview(Base):
    __tablename__ = "question_reviews"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(String(100), nullable=False, index=True)
    action = Column(String(40), nullable=False, index=True)
    comment = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class Download(Base):
    """Audit row for every export (Excel or PDF)."""

    __tablename__ = "downloads"

    id = Column(Integer, primary_key=True, index=True)
    file_format = Column(String(10), nullable=False, index=True)   # "excel" | "pdf"
    exported_by = Column(String(100), nullable=True)
    question_count = Column(Integer, nullable=False, default=0)
    filters_json = Column(Text, nullable=True)                      # JSON-encoded snapshot
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class MovementLog(Base):
    """Audit row for every question status change."""

    __tablename__ = "movement_logs"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(
        Integer,
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status = Column(String(30), nullable=False, index=True)
    to_status = Column(String(30), nullable=False, index=True)
    moved_by = Column(String(100), nullable=True)
    moved_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    comment = Column(Text, nullable=True)


class AuditLog(Base):
    """Audit row for RBAC, question, and workflow changes."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(80), nullable=False, index=True)
    entity_id = Column(Integer, nullable=True, index=True)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
