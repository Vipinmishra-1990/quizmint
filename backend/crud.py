"""
crud.py
-------
Database helpers used by the question routes.
"""

import json
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from models import Download, Question
from schemas import BulkDeleteResponse, BulkStatusResponse, QuestionCreate, QuestionUpdate
from validators import (
    DELETABLE_STATUSES,
    VALID_STATUS,
    can_delete,
    normalize_status,
    validate_question,
    validate_status_transition,
)


# Statuses tracked in every aggregation bucket.
BUCKET_STATUSES = ["uploaded", "draft", "submitted", "approved", "rejected"]


def _empty_bucket() -> Dict[str, int]:
    bucket = {"total": 0}
    for status in BUCKET_STATUSES:
        bucket[status] = 0
    return bucket


def create_question(db: Session, payload: QuestionCreate) -> Question:
    data = payload.model_dump()
    validate_question(data)
    question = Question(**data)
    db.add(question)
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
    if upload_batch_id:
        query = query.filter(Question.upload_batch_id == upload_batch_id)

    return query


def update_question(db: Session, question_id: int, payload: QuestionUpdate) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None

    incoming = payload.model_dump(exclude_unset=True)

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

    db.commit()
    db.refresh(question)
    return question


def delete_question(db: Session, question_id: int) -> bool:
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
    db.delete(question)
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
) -> Optional[Question]:
    question = get_question(db, question_id)
    if not question:
        return None

    target = validate_status_transition(question.status, new_status)
    question.status = target
    if reviewed_by:
        question.reviewed_by = reviewed_by

    db.commit()
    db.refresh(question)
    return question


def bulk_change_status(
    db: Session,
    question_ids: List[int],
    new_status: str,
    reviewed_by: Optional[str] = None,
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
            validate_status_transition(question.status, target)
        except HTTPException as exc:
            failed_items.append({"question_id": question_id, "reason": str(exc.detail)})
            continue

        question.status = target
        if reviewed_by:
            question.reviewed_by = reviewed_by
        updated_count += 1

    if updated_count:
        db.commit()

    return BulkStatusResponse(
        requested_count=len(question_ids),
        updated_count=updated_count,
        failed_items=failed_items,
    )


def _status_counts(rows) -> Dict[str, int]:
    result = _empty_bucket()
    for status, count in rows:
        key = (status or "").lower()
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
        key = (status or "").lower()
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
        key = (status or "").lower()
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
        status_key = (status or "").lower()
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
        key = (status or "").lower()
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
        key = (status or "").lower()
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
