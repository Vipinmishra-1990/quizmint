"""
models.py
---------
SQLAlchemy ORM models for QuizMint.

Tables
------
- questions     : the question bank (status drives the workflow)
- downloads     : audit log of every Excel/PDF export

Workflow rule
-------------
Uploaded, Draft, Submitted, Approved, and Rejected are not separate tables.
A question moves between lists by updating only the `status` column.
"""

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from database import Base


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
    status = Column(String(20), nullable=False, default="Uploaded", index=True)

    # Groups all rows from one Excel upload. NULL for manually-created questions.
    upload_batch_id = Column(String(64), nullable=True, index=True)

    created_by = Column(String(100), nullable=True)
    reviewed_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Download(Base):
    """Audit row for every export (Excel or PDF)."""

    __tablename__ = "downloads"

    id = Column(Integer, primary_key=True, index=True)
    file_format = Column(String(10), nullable=False, index=True)   # "excel" | "pdf"
    exported_by = Column(String(100), nullable=True)
    question_count = Column(Integer, nullable=False, default=0)
    filters_json = Column(Text, nullable=True)                      # JSON-encoded snapshot
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
