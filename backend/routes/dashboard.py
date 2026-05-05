from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

import crud
from database import get_db
from models import Question
from schemas import AuditLogOut, MovementLogOut
from security import get_current_user, require_any_role, role_name

router = APIRouter(tags=["dashboard"])


def _dashboard_allowed(current_user):
    require_any_role(current_user, ["Super Admin", "Content Manager", "QA Lead"])


@router.get("/dashboard/counts")
def dashboard_counts(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _dashboard_allowed(current_user)
    return crud.dashboard_summary(db)["overall"]


@router.get("/dashboard/status-wise")
def dashboard_status_wise(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _dashboard_allowed(current_user)
    rows = db.query(Question.status, func.count(Question.id)).group_by(Question.status).order_by(Question.status).all()
    return [{"status": status or "Unspecified", "total": count} for status, count in rows]


@router.get("/dashboard/subject-wise")
def dashboard_subject_wise(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _dashboard_allowed(current_user)
    rows = db.query(Question.subject, func.count(Question.id)).group_by(Question.subject).order_by(Question.subject).all()
    return [{"subject": subject or "Unspecified", "total": count} for subject, count in rows]


@router.get("/dashboard/reviewer-workload")
def dashboard_reviewer_workload(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _dashboard_allowed(current_user)
    return crud.reviewer_workload(db)


@router.get("/movement-logs", response_model=List[MovementLogOut])
def movement_logs(
    limit: int = Query(500, le=2000),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Content Manager", "QA Lead"])
    return crud.list_movement_logs(db, limit=limit)


@router.get("/audit-logs", response_model=List[AuditLogOut])
def audit_logs(
    limit: int = Query(500, le=2000),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin"])
    return crud.list_audit_logs(db, limit=limit)
