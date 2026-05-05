"""
schemas.py
----------
Pydantic request and response models for the Question Bank API.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class QuestionCreate(BaseModel):
    question_text: str
    question_type: str = "MCQ-4"

    case_text: Optional[str] = None
    image_url: Optional[str] = None

    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    option_e: Optional[str] = None

    correct_answer: Optional[str] = None
    correct_answers: Optional[str] = None

    explanation: Optional[str] = None
    domain: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    difficulty: Optional[str] = "Easy"
    class_level: Optional[str] = None
    skill: Optional[str] = None
    tags: Optional[str] = None

    # Manually added questions go straight to Draft (skip Upload Review).
    status: Optional[str] = "Draft"
    created_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    upload_batch_id: Optional[str] = None


class QuestionUpdate(BaseModel):
    question_text: Optional[str] = None
    question_type: Optional[str] = None
    case_text: Optional[str] = None
    image_url: Optional[str] = None
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    option_e: Optional[str] = None
    correct_answer: Optional[str] = None
    correct_answers: Optional[str] = None
    explanation: Optional[str] = None
    domain: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    difficulty: Optional[str] = None
    class_level: Optional[str] = None
    skill: Optional[str] = None
    tags: Optional[str] = None
    status: Optional[str] = None
    created_by: Optional[str] = None
    reviewed_by: Optional[str] = None


class QuestionOut(BaseModel):
    id: int
    question_text: str
    question_type: str
    case_text: Optional[str] = None
    image_url: Optional[str] = None
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    option_e: Optional[str] = None
    correct_answer: Optional[str] = None
    correct_answers: Optional[str] = None
    explanation: Optional[str] = None
    domain: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    difficulty: Optional[str] = None
    class_level: Optional[str] = None
    skill: Optional[str] = None
    tags: Optional[str] = None
    status: str
    upload_batch_id: Optional[str] = None
    created_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class StatusUpdate(BaseModel):
    status: str
    reviewed_by: Optional[str] = None


class BulkStatusUpdate(BaseModel):
    question_ids: List[int] = Field(..., min_length=1)
    new_status: str
    reviewed_by: Optional[str] = None


class BulkStatusFailedItem(BaseModel):
    question_id: int
    reason: str


class BulkStatusResponse(BaseModel):
    requested_count: int
    updated_count: int
    failed_items: List[BulkStatusFailedItem]


class BulkDeleteRequest(BaseModel):
    question_ids: List[int] = Field(..., min_length=1)


class BulkDeleteFailedItem(BaseModel):
    question_id: int
    reason: str


class BulkDeleteResponse(BaseModel):
    requested_count: int
    deleted_count: int
    failed_items: List[BulkDeleteFailedItem]


class DashboardBucket(BaseModel):
    total: int = 0
    uploaded: int = 0
    draft: int = 0
    submitted: int = 0
    approved: int = 0
    rejected: int = 0


class DashboardRow(DashboardBucket):
    domain: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    skill: Optional[str] = None
    class_level: Optional[str] = None
    difficulty: Optional[str] = None
    question_type: Optional[str] = None


class ApprovedBankSummary(BaseModel):
    subject_wise_approved: List[Dict[str, Any]]
    topic_wise_approved: List[Dict[str, Any]]
    skill_wise_approved: List[Dict[str, Any]]


class DashboardSummary(BaseModel):
    overall: DashboardBucket
    kpis: Dict[str, int]
    domain_wise: List[Dict[str, Any]]
    domain_breakdown: List[Dict[str, Any]]
    summary_rows: List[Dict[str, Any]]
    subject_wise: List[Dict[str, Any]]
    class_level_wise: List[Dict[str, Any]]
    difficulty_wise: List[Dict[str, Any]]
    question_type_wise: List[Dict[str, Any]]
    approved_bank: ApprovedBankSummary


class DownloadLogOut(BaseModel):
    id: int
    file_format: str
    exported_by: Optional[str] = None
    question_count: int
    filters_json: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
