"""
crud.py
-------
Database helpers used by the question routes.
"""

import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from models import AuditLog, Download, MovementLog, Question, QuestionAssignment, QuestionReview, Role, User
from schemas import BulkDeleteResponse, BulkStatusResponse, QuestionCreate, QuestionUpdate
from validators import (
    DELETABLE_STATUSES,
    VALID_STATUS,
    can_delete,
    normalize_status,
    validate_question,
    validate_status_transition,
)


# Statuses tracked in every aggregation bucket. Values are API/database labels;
# keys are response field names used by the dashboard.
STATUS_BUCKET_FIELDS = {
    "Uploaded": "uploaded",
    "Draft": "draft",
    "Submitted for Review": "submitted_for_review",
    "Assigned for Review": "assigned_for_review",
    "Under Review": "under_review",
    "Approved": "approved",
    "Rejected": "rejected",
    "Sent Back": "sent_back",
    "Duplicate": "duplicate",
    "Submitted": "submitted",
    "Locked": "locked",
}
BUCKET_STATUSES = list(STATUS_BUCKET_FIELDS.values())


def _actor(reviewed_by: Optional[str] = None, moved_by: Optional[str] = None) -> Optional[str]:
    return moved_by or reviewed_by


def actor_label(user: Optional[User] = None, fallback: Optional[str] = None) -> Optional[str]:
    if user:
        return user.email or user.name
    return fallback


def _audit_user_id(user: Optional[User]) -> Optional[int]:
    return user.id if user else None


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[int] = None,
    user: Optional[User] = None,
    old_value: Optional[Any] = None,
    new_value: Optional[Any] = None,
) -> None:
    db.add(
        AuditLog(
            user_id=_audit_user_id(user),
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_value=json.dumps(old_value, default=str) if old_value is not None else None,
            new_value=json.dumps(new_value, default=str) if new_value is not None else None,
        )
    )


def _log_status_change(
    db: Session,
    question: Question,
    from_status: str,
    to_status: str,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> None:
    if from_status == to_status:
        return
    db.add(
        MovementLog(
            question_id=question.id,
            from_status=from_status,
            to_status=to_status,
            moved_by=moved_by,
            comment=comment,
        )
    )


def _ensure_editable(question: Question) -> None:
    if question.is_locked or question.status in {"Submitted", "Locked"}:
        raise HTTPException(
            status_code=400,
            detail="Submitted/locked questions cannot be edited",
        )


def _ensure_submit_allowed(question: Question) -> None:
    if question.status != "Approved":
        raise HTTPException(
            status_code=400,
            detail="Only approved questions can be submitted",
        )


def _apply_status_change(
    db: Session,
    question: Question,
    new_status: str,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Question:
    target = normalize_status(new_status)
    if target == "Submitted":
        _ensure_submit_allowed(question)

    from_status = question.status
    target = validate_status_transition(from_status, target)

    if target != from_status:
        question.status = target
        if target in {"Submitted", "Locked"}:
            question.is_locked = True
        elif target in {"Draft", "Sent Back", "Submitted for Review", "Assigned for Review", "Under Review", "Approved", "Rejected", "Duplicate"}:
            question.is_locked = False
        _log_status_change(
            db,
            question,
            from_status=from_status,
            to_status=target,
            moved_by=_actor(reviewed_by, moved_by),
            comment=comment,
        )
    if reviewed_by:
        question.reviewed_by = reviewed_by
    return question


def _empty_bucket() -> Dict[str, int]:
    bucket = {"total": 0}
    for status in BUCKET_STATUSES:
        bucket[status] = 0
    return bucket


def create_question(db: Session, payload: QuestionCreate, user: Optional[User] = None) -> Question:
    data = payload.model_dump()
    if user and not data.get("created_by"):
        data["created_by"] = user.email
    validate_question(data)
    question = Question(**data)
    db.add(question)
    db.flush()
    log_audit(
        db,
        action="question.create",
        entity_type="question",
        entity_id=question.id,
        user=user,
        new_value={"status": question.status, "created_by": question.created_by},
    )
    db.commit()
    db.refresh(question)
    return question


def get_question(db: Session, question_id: int) -> Optional[Question]:
    return db.query(Question).filter(Question.id == question_id).first()


def list_questions(
    db: Session,
    keyword: Optional[str] = None,
    domain: Optional[str] = None,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    subtopic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    class_level: Optional[str] = None,
    skill: Optional[str] = None,
    tags: Optional[str] = None,
    status: Optional[str] = None,
    created_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    assigned_to: Optional[str] = None,
    upload_batch_id: Optional[str] = None,
    question_ids: Optional[List[int]] = None,
    skip: int = 0,
    limit: int = 500,
) -> List[Question]:
    query = apply_question_filters(
        db.query(Question),
        keyword=keyword,
        domain=domain,
        subject=subject,
        topic=topic,
        subtopic=subtopic,
        difficulty=difficulty,
        question_type=question_type,
        class_level=class_level,
        skill=skill,
        tags=tags,
        status=status,
        created_by=created_by,
        reviewed_by=reviewed_by,
        assigned_to=assigned_to,
        upload_batch_id=upload_batch_id,
        question_ids=question_ids,
    )

    return query.order_by(Question.id.desc()).offset(skip).limit(limit).all()


def apply_question_filters(
    query,
    keyword: Optional[str] = None,
    domain: Optional[str] = None,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    subtopic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    class_level: Optional[str] = None,
    skill: Optional[str] = None,
    tags: Optional[str] = None,
    status: Optional[str] = None,
    created_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    assigned_to: Optional[str] = None,
    upload_batch_id: Optional[str] = None,
    question_ids: Optional[List[int]] = None,
):
    """Apply one shared filter rule-set for list, export, and dashboard analytics."""
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                Question.question_text.ilike(like),
                Question.case_text.ilike(like),
                Question.explanation.ilike(like),
                Question.domain.ilike(like),
                Question.subject.ilike(like),
                Question.topic.ilike(like),
                Question.subtopic.ilike(like),
                Question.skill.ilike(like),
                Question.tags.ilike(like),
            )
        )

    if question_ids:
        query = query.filter(Question.id.in_(question_ids))
    if domain:
        query = query.filter(
            or_(
                Question.domain.ilike(f"%{domain}%"),
                (Question.domain.is_(None)) & (Question.subject.ilike(f"%{domain}%")),
            )
        )
    if subject:
        query = query.filter(Question.subject.ilike(f"%{subject}%"))
    if topic:
        query = query.filter(Question.topic.ilike(f"%{topic}%"))
    if subtopic:
        query = query.filter(Question.subtopic.ilike(f"%{subtopic}%"))
    if difficulty:
        query = query.filter(Question.difficulty == difficulty)
    if question_type:
        query = query.filter(Question.question_type == question_type)
    if class_level:
        query = query.filter(Question.class_level.ilike(f"%{class_level}%"))
    if skill:
        query = query.filter(Question.skill.ilike(f"%{skill}%"))
    if tags:
        query = query.filter(Question.tags.ilike(f"%{tags}%"))
    if status:
        query = query.filter(Question.status == status)
    if created_by:
        query = query.filter(Question.created_by.ilike(f"%{created_by}%"))
    if reviewed_by:
        query = query.filter(Question.reviewed_by.ilike(f"%{reviewed_by}%"))
    if assigned_to:
        query = query.filter(Question.assigned_to.ilike(f"%{assigned_to}%"))
    if upload_batch_id:
        query = query.filter(Question.upload_batch_id == upload_batch_id)

    return query


def update_question(db: Session, question_id: int, payload: QuestionUpdate, user: Optional[User] = None) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None

    incoming = payload.model_dump(exclude_unset=True)
    if incoming:
        _ensure_editable(question)

    from_status = question.status
    if "status" in incoming and incoming["status"] != question.status:
        incoming["status"] = validate_status_transition(question.status, incoming["status"])

    merged = {column.name: getattr(question, column.name) for column in Question.__table__.columns}
    merged.update(incoming)
    validate_question(merged)

    for key, value in incoming.items():
        setattr(question, key, merged.get(key, value))

    if "correct_answer" in incoming or "correct_answers" in incoming:
        question.correct_answer = merged.get("correct_answer")
        question.correct_answers = merged.get("correct_answers")

    if "status" in incoming and incoming["status"] != from_status:
        _log_status_change(
            db,
            question,
            from_status=from_status,
            to_status=incoming["status"],
            moved_by=question.reviewed_by,
            comment="Status changed during question update",
        )
    if incoming:
        log_audit(
            db,
            action="question.update",
            entity_type="question",
            entity_id=question.id,
            user=user,
            old_value={"status": from_status},
            new_value=incoming,
        )

    db.commit()
    db.refresh(question)
    return question


def delete_question(db: Session, question_id: int, user: Optional[User] = None) -> bool:
    """Hard-delete. Approved and Submitted rows are protected and raise 400."""
    question = get_question(db, question_id)
    if not question:
        return False
    if not can_delete(question.status):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Cannot delete a question with status '{question.status}'. "
                f"Only {sorted(DELETABLE_STATUSES)} questions may be deleted."
            ),
        )
    old_value = {"status": question.status, "question_text": question.question_text}
    db.delete(question)
    log_audit(
        db,
        action="question.delete",
        entity_type="question",
        entity_id=question_id,
        user=user,
        old_value=old_value,
    )
    db.commit()
    return True


def bulk_delete_questions(
    db: Session,
    question_ids: List[int],
    allowed_statuses: Optional[set] = None,
) -> BulkDeleteResponse:
    """Bulk hard-delete with per-row reason logging."""
    effective_allowed = allowed_statuses if allowed_statuses is not None else DELETABLE_STATUSES

    questions = db.query(Question).filter(Question.id.in_(question_ids)).all()
    found_by_id = {question.id: question for question in questions}

    failed_items = []
    deleted_count = 0

    for question_id in question_ids:
        question = found_by_id.get(question_id)
        if not question:
            failed_items.append({"question_id": question_id, "reason": "Question not found"})
            continue
        if question.status not in effective_allowed:
            failed_items.append({
                "question_id": question_id,
                "reason": (
                    f"Status '{question.status}' is locked. "
                    f"Only {', '.join(sorted(effective_allowed))} can be deleted."
                ),
            })
            continue

        db.delete(question)
        deleted_count += 1

    if deleted_count:
        db.commit()

    return BulkDeleteResponse(
        requested_count=len(question_ids),
        deleted_count=deleted_count,
        failed_items=failed_items,
    )


def change_status(
    db: Session,
    question_id: int,
    new_status: str,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None

    _apply_status_change(
        db,
        question,
        new_status,
        reviewed_by=reviewed_by,
        moved_by=moved_by,
        comment=comment,
    )

    db.commit()
    db.refresh(question)
    return question


def bulk_change_status(
    db: Session,
    question_ids: List[int],
    new_status: str,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> BulkStatusResponse:
    target = normalize_status(new_status)
    questions = db.query(Question).filter(Question.id.in_(question_ids)).all()
    found_by_id = {question.id: question for question in questions}

    failed_items = []
    updated_count = 0

    for question_id in question_ids:
        question = found_by_id.get(question_id)
        if not question:
            failed_items.append({"question_id": question_id, "reason": "Question not found"})
            continue

        try:
            _apply_status_change(
                db,
                question,
                target,
                reviewed_by=reviewed_by,
                moved_by=moved_by,
                comment=comment,
            )
        except HTTPException as exc:
            failed_items.append({"question_id": question_id, "reason": str(exc.detail)})
            continue

        updated_count += 1

    if updated_count:
        db.commit()

    return BulkStatusResponse(
        requested_count=len(question_ids),
        updated_count=updated_count,
        failed_items=failed_items,
        invalid_question_ids=[item["question_id"] for item in failed_items],
    )


def _require_comment(comment: Optional[str], action: str) -> None:
    if not comment or not comment.strip():
        raise HTTPException(status_code=400, detail=f"{action} requires a comment")


def _require_assigned_reviewer(question: Question, user: Optional[User]) -> None:
    if not user:
        return
    role = user.role.name if user.role else ""
    if role == "Super Admin":
        return
    if role == "Reviewer" and question.assigned_to != user.email:
        raise HTTPException(status_code=403, detail="Reviewer can only act on assigned questions")


def _mark_assignment_status(db: Session, question_id: int, status: str) -> None:
    assignments = (
        db.query(QuestionAssignment)
        .filter(QuestionAssignment.question_id == question_id, QuestionAssignment.status == "Active")
        .all()
    )
    for assignment in assignments:
        assignment.status = status


def submit_for_review(
    db: Session,
    question_id: int,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None
    _ensure_editable(question)
    if question.status not in {"Draft", "Sent Back"}:
        raise HTTPException(status_code=400, detail="Only Draft or Sent Back questions can be submitted for review")
    actor = actor_label(user, moved_by)
    from_status = question.status
    _apply_status_change(db, question, "Submitted for Review", moved_by=actor, comment=comment)
    question.assigned_to = None
    log_audit(
        db,
        action="workflow.submit_for_review",
        entity_type="question",
        entity_id=question.id,
        user=user,
        old_value={"status": from_status},
        new_value={"status": question.status},
    )
    db.commit()
    db.refresh(question)
    return question


def assign_reviewer(
    db: Session,
    question_id: int,
    assigned_to: str,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None
    _ensure_editable(question)
    if question.status not in {"Draft", "Submitted for Review", "Assigned for Review", "Sent Back"}:
        raise HTTPException(status_code=400, detail="Only Draft, Submitted for Review, Sent Back, or already assigned questions can be assigned")
    reviewer = db.query(User).filter(User.email == assigned_to).first()
    if not reviewer or not reviewer.is_active or not reviewer.role or reviewer.role.name != "Reviewer":
        raise HTTPException(status_code=400, detail="assigned_to must be an active Reviewer email")
    actor = actor_label(user, moved_by)
    from_status = question.status
    question.assigned_to = assigned_to
    _mark_assignment_status(db, question.id, "Reassigned")
    db.add(
        QuestionAssignment(
            question_id=question.id,
            assigned_by=actor or "system",
            assigned_to=assigned_to,
            status="Active",
        )
    )
    _apply_status_change(db, question, "Assigned for Review", moved_by=actor, comment=comment or f"Assigned to {assigned_to}")
    log_audit(
        db,
        action="workflow.assign_reviewer",
        entity_type="question",
        entity_id=question.id,
        user=user,
        old_value={"status": from_status, "assigned_to": None},
        new_value={"status": question.status, "assigned_to": assigned_to},
    )
    db.commit()
    db.refresh(question)
    return question


def start_review(
    db: Session,
    question_id: int,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None
    _ensure_editable(question)
    if question.status != "Assigned for Review":
        raise HTTPException(status_code=400, detail="Only assigned questions can move under review")
    _require_assigned_reviewer(question, user)
    actor = actor_label(user, moved_by)
    _apply_status_change(db, question, "Under Review", reviewed_by=actor, moved_by=actor, comment=comment or "Review started")
    log_audit(db, "workflow.start_review", "question", question.id, user, {"status": "Assigned for Review"}, {"status": "Under Review"})
    db.commit()
    db.refresh(question)
    return question


def review_question(
    db: Session,
    question_id: int,
    action: str,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    normalized_action = normalize_status(action)
    if normalized_action not in {"Approved", "Rejected", "Sent Back", "Duplicate"}:
        raise HTTPException(status_code=400, detail="Review action must be Approved, Rejected, Sent Back, or Duplicate")
    if normalized_action in {"Rejected", "Sent Back"}:
        _require_comment(comment, normalized_action)

    question = get_question(db, question_id)
    if not question:
        return None
    _ensure_editable(question)
    if question.status not in {"Under Review", "Assigned for Review"}:
        raise HTTPException(status_code=400, detail="Only assigned or under-review questions can be reviewed")
    _require_assigned_reviewer(question, user)

    actor = actor_label(user, moved_by)
    old_status = question.status
    _apply_status_change(db, question, normalized_action, reviewed_by=actor, moved_by=actor, comment=comment)
    question.reviewed_by = actor
    if normalized_action in {"Approved", "Rejected", "Sent Back", "Duplicate"}:
        _mark_assignment_status(db, question.id, "Completed")
        question.assigned_to = question.created_by if normalized_action == "Sent Back" else None
    db.add(
        QuestionReview(
            question_id=question.id,
            reviewer_id=actor or "system",
            action=normalized_action,
            comment=comment,
        )
    )
    log_audit(
        db,
        action=f"workflow.review.{normalized_action.lower().replace(' ', '_')}",
        entity_type="question",
        entity_id=question.id,
        user=user,
        old_value={"status": old_status},
        new_value={"status": question.status, "comment": comment},
    )
    db.commit()
    db.refresh(question)
    return question


def approve_question(
    db: Session,
    question_id: int,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> Optional[Question]:
    return review_question(db, question_id, "Approved", user=user, moved_by=_actor(reviewed_by, moved_by), comment=comment)


def reject_question(
    db: Session,
    question_id: int,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> Optional[Question]:
    return review_question(db, question_id, "Rejected", user=user, moved_by=_actor(reviewed_by, moved_by), comment=comment)


def final_submit_question(
    db: Session,
    question_id: int,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None
    if question.status != "Approved":
        raise HTTPException(status_code=400, detail="Only approved questions can be submitted")
    actor = actor_label(user, moved_by)
    _apply_status_change(db, question, "Submitted", reviewed_by=actor, moved_by=actor, comment=comment or "Final submitted")
    question.final_approved_by = actor
    question.assigned_to = None
    question.is_locked = True
    log_audit(db, "workflow.final_submit", "question", question.id, user, {"status": "Approved"}, {"status": "Submitted", "is_locked": True})
    db.commit()
    db.refresh(question)
    return question


def submit_question(
    db: Session,
    question_id: int,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> Optional[Question]:
    return final_submit_question(db, question_id, user=user, moved_by=_actor(reviewed_by, moved_by), comment=comment)


def send_back_question(
    db: Session,
    question_id: int,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> Optional[Question]:
    _require_comment(comment, "Send Back")
    question = get_question(db, question_id)
    if not question:
        return None
    _ensure_editable(question)
    actor = actor_label(user, _actor(reviewed_by, moved_by))
    old_status = question.status
    if question.status in {"Under Review", "Assigned for Review"}:
        _require_assigned_reviewer(question, user)
        target = "Sent Back"
    elif question.status == "Approved":
        target = "Sent Back"
    else:
        raise HTTPException(status_code=400, detail="Only approved or under-review questions can be sent back")
    _apply_status_change(db, question, target, reviewed_by=actor, moved_by=actor, comment=comment)
    question.assigned_to = question.created_by
    _mark_assignment_status(db, question.id, "Completed")
    log_audit(db, "workflow.send_back", "question", question.id, user, {"status": old_status}, {"status": target, "comment": comment})
    db.commit()
    db.refresh(question)
    return question


def mark_duplicate_question(
    db: Session,
    question_id: int,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> Optional[Question]:
    return review_question(db, question_id, "Duplicate", user=user, moved_by=moved_by, comment=comment)


def _bulk_transition_from(
    db: Session,
    question_ids: List[int],
    required_status: str,
    target_status: str,
    invalid_reason: str,
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> BulkStatusResponse:
    questions = db.query(Question).filter(Question.id.in_(question_ids)).all()
    found_by_id = {question.id: question for question in questions}

    failed_items = []
    updated_count = 0

    for question_id in question_ids:
        question = found_by_id.get(question_id)
        if not question:
            failed_items.append({"question_id": question_id, "reason": "Question not found"})
            continue
        if question.status != required_status:
            failed_items.append({"question_id": question_id, "reason": invalid_reason})
            continue

        try:
            _apply_status_change(
                db,
                question,
                target_status,
                reviewed_by=reviewed_by,
                moved_by=moved_by,
                comment=comment,
            )
        except HTTPException as exc:
            failed_items.append({"question_id": question_id, "reason": str(exc.detail)})
            continue

        updated_count += 1

    if updated_count:
        db.commit()

    return BulkStatusResponse(
        requested_count=len(question_ids),
        updated_count=updated_count,
        failed_items=failed_items,
        invalid_question_ids=[item["question_id"] for item in failed_items],
    )


def bulk_approve_questions(
    db: Session,
    question_ids: List[int],
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> BulkStatusResponse:
    return _bulk_review_action(db, question_ids, "Approved", user=user, moved_by=_actor(reviewed_by, moved_by), comment=comment)


def bulk_reject_questions(
    db: Session,
    question_ids: List[int],
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> BulkStatusResponse:
    _require_comment(comment, "Bulk reject")
    return _bulk_review_action(db, question_ids, "Rejected", user=user, moved_by=_actor(reviewed_by, moved_by), comment=comment)


def bulk_submit_questions(
    db: Session,
    question_ids: List[int],
    reviewed_by: Optional[str] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
    user: Optional[User] = None,
) -> BulkStatusResponse:
    failed_items = []
    updated_count = 0
    for question_id in question_ids:
        try:
            question = get_question(db, question_id)
            if not question:
                failed_items.append({"question_id": question_id, "reason": "Question not found"})
                continue
            if question.status != "Approved":
                failed_items.append({"question_id": question_id, "reason": "Only approved questions can be submitted"})
                continue
            final_submit_question(db, question_id, user=user, moved_by=_actor(reviewed_by, moved_by), comment=comment)
            updated_count += 1
        except HTTPException as exc:
            db.rollback()
            failed_items.append({"question_id": question_id, "reason": str(exc.detail)})

    return BulkStatusResponse(
        requested_count=len(question_ids),
        updated_count=updated_count,
        failed_items=failed_items,
        invalid_question_ids=[item["question_id"] for item in failed_items],
    )


def bulk_assign_questions(
    db: Session,
    question_ids: List[int],
    assigned_to: str,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> BulkStatusResponse:
    failed_items = []
    updated_count = 0
    for question_id in question_ids:
        try:
            if not assign_reviewer(db, question_id, assigned_to, user=user, moved_by=moved_by, comment=comment):
                failed_items.append({"question_id": question_id, "reason": "Question not found"})
                continue
            updated_count += 1
        except HTTPException as exc:
            db.rollback()
            failed_items.append({"question_id": question_id, "reason": str(exc.detail)})
    return BulkStatusResponse(
        requested_count=len(question_ids),
        updated_count=updated_count,
        failed_items=failed_items,
        invalid_question_ids=[item["question_id"] for item in failed_items],
    )


def _bulk_review_action(
    db: Session,
    question_ids: List[int],
    action: str,
    user: Optional[User] = None,
    moved_by: Optional[str] = None,
    comment: Optional[str] = None,
) -> BulkStatusResponse:
    failed_items = []
    updated_count = 0
    for question_id in question_ids:
        try:
            if not review_question(db, question_id, action, user=user, moved_by=moved_by, comment=comment):
                failed_items.append({"question_id": question_id, "reason": "Question not found"})
                continue
            updated_count += 1
        except HTTPException as exc:
            db.rollback()
            failed_items.append({"question_id": question_id, "reason": str(exc.detail)})
    return BulkStatusResponse(
        requested_count=len(question_ids),
        updated_count=updated_count,
        failed_items=failed_items,
        invalid_question_ids=[item["question_id"] for item in failed_items],
    )


def _status_counts(rows) -> Dict[str, int]:
    result = _empty_bucket()
    for status, count in rows:
        key = STATUS_BUCKET_FIELDS.get(status or "")
        result["total"] += count
        if key in result:
            result[key] += count
    return result


def _grouped_summary(db: Session, scope, column_name: str, output_name: str) -> List[dict]:
    column = getattr(scope.c, column_name)
    rows = db.query(column, scope.c.status, func.count(scope.c.id)).group_by(column, scope.c.status).order_by(column).all()
    grouped: Dict[str, dict] = {}
    for value, status, count in rows:
        label = value or "Unspecified"
        if label not in grouped:
            grouped[label] = {output_name: label, **_empty_bucket()}
        grouped[label]["total"] += count
        key = STATUS_BUCKET_FIELDS.get(status or "")
        if key in grouped[label]:
            grouped[label][key] += count
    return list(grouped.values())


def _domain_label(domain: Optional[str], subject: Optional[str]) -> str:
    return domain or subject or "General"


def _domain_wise_summary(db: Session, scope) -> List[dict]:
    rows = (
        db.query(scope.c.domain, scope.c.subject, scope.c.status, func.count(scope.c.id))
        .group_by(scope.c.domain, scope.c.subject, scope.c.status)
        .all()
    )
    grouped: Dict[str, dict] = {}
    for domain, subject, status, count in rows:
        label = _domain_label(domain, subject)
        if label not in grouped:
            grouped[label] = {"domain": label, **_empty_bucket()}
        grouped[label]["total"] += count
        key = STATUS_BUCKET_FIELDS.get(status or "")
        if key in grouped[label]:
            grouped[label][key] += count
    return sorted(grouped.values(), key=lambda item: item["total"], reverse=True)


def _domain_breakdown_summary(db: Session, scope) -> List[dict]:
    rows = (
        db.query(
            scope.c.domain,
            scope.c.subject,
            scope.c.class_level,
            scope.c.topic,
            scope.c.subtopic,
            scope.c.skill,
            scope.c.difficulty,
            scope.c.status,
            func.count(scope.c.id),
        )
        .group_by(
            scope.c.domain,
            scope.c.subject,
            scope.c.class_level,
            scope.c.topic,
            scope.c.subtopic,
            scope.c.skill,
            scope.c.difficulty,
            scope.c.status,
        )
        .order_by(scope.c.class_level, scope.c.subject, scope.c.topic, scope.c.subtopic, scope.c.skill, scope.c.difficulty)
        .all()
    )
    grouped: Dict[tuple, dict] = {}
    for domain, subject, class_level, topic, subtopic, skill, difficulty, status, count in rows:
        key_tuple = (
            _domain_label(domain, subject),
            class_level or "Unspecified",
            subject or "Unspecified",
            topic or "Unspecified",
            subtopic or "Unspecified",
            skill or "Unspecified",
            difficulty or "Unspecified",
        )
        if key_tuple not in grouped:
            grouped[key_tuple] = {
                "domain": key_tuple[0],
                "class_level": key_tuple[1],
                "subject": key_tuple[2],
                "topic": key_tuple[3],
                "subtopic": key_tuple[4],
                "skill": key_tuple[5],
                "difficulty": key_tuple[6],
                **_empty_bucket(),
            }
        grouped[key_tuple]["total"] += count
        status_key = STATUS_BUCKET_FIELDS.get(status or "")
        if status_key in grouped[key_tuple]:
            grouped[key_tuple][status_key] += count
    return sorted(grouped.values(), key=lambda item: (-item["total"], item["class_level"], item["subject"]))


def _navigation_summary_rows(db: Session, scope) -> List[dict]:
    rows = (
        db.query(
            scope.c.domain,
            scope.c.subject,
            scope.c.class_level,
            scope.c.topic,
            scope.c.subtopic,
            scope.c.skill,
            func.count(scope.c.id),
        )
        .group_by(
            scope.c.domain,
            scope.c.subject,
            scope.c.class_level,
            scope.c.topic,
            scope.c.subtopic,
            scope.c.skill,
        )
        .order_by(scope.c.domain, scope.c.class_level, scope.c.subject, scope.c.topic, scope.c.subtopic, scope.c.skill)
        .all()
    )
    result = []
    for domain, subject, class_level, topic, subtopic, skill, count in rows:
        result.append(
            {
                "domain": _domain_label(domain, subject),
                "class_level": class_level or "Unspecified",
                "subject": subject or "Unspecified",
                "topic": topic or "Unspecified",
                "subtopic": subtopic or "Unspecified",
                "skill": skill or "Unspecified",
                "total": count,
            }
        )
    return sorted(result, key=lambda item: (-item["total"], item["domain"], item["class_level"]))


def _dashboard_kpis(db: Session, scope, total_questions: int) -> Dict[str, int]:
    rows = db.query(scope.c.domain, scope.c.subject, scope.c.class_level).all()
    domains = set()
    subjects = set()
    class_levels = set()
    for domain, subject, class_level in rows:
        domains.add(_domain_label(domain, subject))
        if subject:
            subjects.add(subject)
        if class_level:
            class_levels.add(class_level)
    return {
        "total_domains": len(domains),
        "total_subjects": len(subjects),
        "total_class_levels": len(class_levels),
        "total_questions": total_questions,
    }


def _class_level_summary(db: Session, scope) -> List[dict]:
    rows = (
        db.query(
            scope.c.class_level,
            scope.c.status,
            scope.c.subject,
            scope.c.topic,
            scope.c.skill,
            scope.c.difficulty,
            func.count(scope.c.id),
        )
        .group_by(
            scope.c.class_level,
            scope.c.status,
            scope.c.subject,
            scope.c.topic,
            scope.c.skill,
            scope.c.difficulty,
        )
        .order_by(scope.c.class_level)
        .all()
    )

    grouped: Dict[str, dict] = {}
    for class_level, status, subject, topic, skill, difficulty, count in rows:
        label = class_level or "Unspecified"
        if label not in grouped:
            grouped[label] = {
                "class_level": label,
                **_empty_bucket(),
                "subjects": set(),
                "topics": set(),
                "skills": set(),
                "difficulties": set(),
            }

        grouped[label]["total"] += count
        key = STATUS_BUCKET_FIELDS.get(status or "")
        if key in grouped[label]:
            grouped[label][key] += count

        if subject:
            grouped[label]["subjects"].add(subject)
        if topic:
            grouped[label]["topics"].add(topic)
        if skill:
            grouped[label]["skills"].add(skill)
        if difficulty:
            grouped[label]["difficulties"].add(difficulty)

    result = []
    for item in grouped.values():
        item["subjects"] = sorted(item["subjects"])
        item["topics"] = sorted(item["topics"])
        item["skills"] = sorted(item["skills"])
        item["difficulties"] = sorted(item["difficulties"])
        result.append(item)

    return result


def _approved_counts(db: Session, scope, column_name: str, output_name: str) -> List[dict]:
    column = getattr(scope.c, column_name)
    rows = (
        db.query(column, func.count(scope.c.id))
        .filter(scope.c.status == "Approved")
        .group_by(column)
        .order_by(column)
        .all()
    )
    return [{output_name: value or "Unspecified", "approved": count} for value, count in rows]


def _count_by_column(db: Session, column, output_name: str) -> List[dict]:
    rows = db.query(column, func.count(Question.id)).group_by(column).order_by(func.count(Question.id).desc()).all()
    return [{output_name: value or "Unspecified", "total": count} for value, count in rows]


def powerbi_analytics(db: Session) -> dict:
    status_rows = db.query(Question.status, func.count(Question.id)).group_by(Question.status).all()
    monthly_rows = (
        db.query(func.to_char(Question.created_at, "YYYY-MM"), func.count(Question.id))
        .group_by(func.to_char(Question.created_at, "YYYY-MM"))
        .order_by(func.to_char(Question.created_at, "YYYY-MM"))
        .all()
    )
    reviewer_rows = (
        db.query(Question.reviewed_by, Question.status, func.count(Question.id))
        .filter(Question.reviewed_by.isnot(None))
        .group_by(Question.reviewed_by, Question.status)
        .order_by(Question.reviewed_by)
        .all()
    )

    reviewer_map: Dict[str, dict] = {}
    for reviewer, status, count in reviewer_rows:
        name = reviewer or "Unspecified"
        if name not in reviewer_map:
            reviewer_map[name] = {
                "reviewed_by": name,
                "total_reviewed": 0,
                **{key: 0 for key in BUCKET_STATUSES},
            }
        reviewer_map[name]["total_reviewed"] += count
        key = STATUS_BUCKET_FIELDS.get(status or "")
        if key in reviewer_map[name]:
            reviewer_map[name][key] += count

    return {
        "domain_wise_questions": _domain_wise_summary(db, db.query(Question).subquery()),
        "subject_wise_questions": _count_by_column(db, Question.subject, "subject"),
        "question_status_summary": _status_counts(status_rows),
        "monthly_uploads": [
            {"month": month or "Unspecified", "total": count}
            for month, count in monthly_rows
        ],
        "reviewer_productivity": sorted(
            reviewer_map.values(),
            key=lambda item: item["total_reviewed"],
            reverse=True,
        ),
    }


def dashboard_summary(
    db: Session,
    keyword: Optional[str] = None,
    domain: Optional[str] = None,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    subtopic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    class_level: Optional[str] = None,
    skill: Optional[str] = None,
    tags: Optional[str] = None,
    status: Optional[str] = None,
    created_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    upload_batch_id: Optional[str] = None,
    question_ids: Optional[List[int]] = None,
) -> dict:
    filtered_query = apply_question_filters(
        db.query(Question),
        keyword=keyword,
        domain=domain,
        subject=subject,
        topic=topic,
        subtopic=subtopic,
        difficulty=difficulty,
        question_type=question_type,
        class_level=class_level,
        skill=skill,
        tags=tags,
        status=status,
        created_by=created_by,
        reviewed_by=reviewed_by,
        upload_batch_id=upload_batch_id,
        question_ids=question_ids,
    )
    scope = filtered_query.subquery()

    overall_rows = db.query(scope.c.status, func.count(scope.c.id)).group_by(scope.c.status).all()
    overall = _status_counts(overall_rows)
    domain_breakdown = _domain_breakdown_summary(db, scope)
    summary_rows = _navigation_summary_rows(db, scope)
    return {
        "overall": overall,
        "kpis": _dashboard_kpis(db, scope, overall["total"]),
        "domain_wise": _domain_wise_summary(db, scope),
        "domain_breakdown": domain_breakdown,
        "summary_rows": summary_rows,
        "subject_wise": _grouped_summary(db, scope, "subject", "subject"),
        "class_level_wise": _class_level_summary(db, scope),
        "difficulty_wise": _grouped_summary(db, scope, "difficulty", "difficulty"),
        "question_type_wise": _grouped_summary(db, scope, "question_type", "question_type"),
        "approved_bank": {
            "subject_wise_approved": _approved_counts(db, scope, "subject", "subject"),
            "topic_wise_approved": _approved_counts(db, scope, "topic", "topic"),
            "skill_wise_approved": _approved_counts(db, scope, "skill", "skill"),
        },
    }


# ----------------------------------------------------------------------------
# Download tracking
# ----------------------------------------------------------------------------

def log_download(
    db: Session,
    file_format: str,
    question_count: int,
    filters: Optional[dict] = None,
    exported_by: Optional[str] = None,
) -> Download:
    """Persist one row in the downloads audit table."""
    record = Download(
        file_format=file_format,
        question_count=int(question_count or 0),
        filters_json=json.dumps(filters or {}, default=str),
        exported_by=exported_by,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_downloads(db: Session, limit: int = 200) -> List[Download]:
    return (
        db.query(Download)
        .order_by(Download.created_at.desc(), Download.id.desc())
        .limit(limit)
        .all()
    )


def list_movement_logs(db: Session, limit: int = 500) -> List[MovementLog]:
    return (
        db.query(MovementLog)
        .order_by(MovementLog.moved_at.desc(), MovementLog.id.desc())
        .limit(limit)
        .all()
    )


def list_audit_logs(db: Session, limit: int = 500) -> List[AuditLog]:
    return (
        db.query(AuditLog)
        .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .limit(limit)
        .all()
    )


def reviewer_workload(db: Session) -> List[dict]:
    rows = (
        db.query(Question.assigned_to, Question.status, func.count(Question.id))
        .filter(Question.assigned_to.isnot(None))
        .group_by(Question.assigned_to, Question.status)
        .order_by(Question.assigned_to)
        .all()
    )
    grouped: Dict[str, dict] = {}
    for assigned_to, status, count in rows:
        reviewer = assigned_to or "Unassigned"
        if reviewer not in grouped:
            grouped[reviewer] = {"reviewer": reviewer, **_empty_bucket()}
        grouped[reviewer]["total"] += count
        key = STATUS_BUCKET_FIELDS.get(status or "")
        if key in grouped[reviewer]:
            grouped[reviewer][key] += count
    return sorted(grouped.values(), key=lambda item: item["total"], reverse=True)


def list_roles(db: Session) -> List[Role]:
    return db.query(Role).order_by(Role.name).all()
