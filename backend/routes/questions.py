"""
routes/questions.py
-------------------
Question Bank API endpoints.
"""

import io
from pathlib import Path
from typing import List, Optional
from uuid import uuid4
from xml.sax.saxutils import escape

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

import crud
from database import get_db
from models import Question
from schemas import (
    AssignReviewerRequest,
    BulkAssignRequest,
    BulkStatusActionRequest,
    BulkDeleteRequest,
    BulkDeleteResponse,
    BulkStatusResponse,
    BulkStatusUpdate,
    DashboardSummary,
    DownloadLogOut,
    QuestionActionRequest,
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    ReviewActionRequest,
    StatusActionRequest,
    StatusUpdate,
)
from security import get_current_user, require_any_role, role_name
from validators import validate_question

router = APIRouter(prefix="/questions", tags=["questions"])

BACKEND_DIR = Path(__file__).resolve().parents[1]
IMAGE_DIR = BACKEND_DIR / "uploads" / "question_images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024

EXCEL_REQUIRED_COLUMNS = {
    "question_text",
    "question_type",
    "correct_answers",
    "subject",
    "difficulty",
    "created_by",
}
EXCEL_COLUMNS = [
    "question_text",
    "question_type",
    "case_text",
    "image_url",
    "option_a",
    "option_b",
    "option_c",
    "option_d",
    "option_e",
    "correct_answer",
    "correct_answers",
    "explanation",
    "domain",
    "subject",
    "topic",
    "subtopic",
    "difficulty",
    "class_level",
    "skill",
    "tags",
    "status",
    "created_by",
    "reviewed_by",
    "assigned_to",
    "final_approved_by",
    "is_locked",
]

EXPORT_COLUMNS = [
    "id",
    "question_text",
    "case_text",
    "question_type",
    "option_a",
    "option_b",
    "option_c",
    "option_d",
    "option_e",
    "correct_answers",
    "explanation",
    "domain",
    "subject",
    "topic",
    "subtopic",
    "difficulty",
    "class_level",
    "skill",
    "tags",
    "status",
    "created_by",
    "reviewed_by",
    "assigned_to",
    "final_approved_by",
    "is_locked",
    "image_url",
    "created_at",
    "updated_at",
]

TEMPLATE_QUESTION_TYPES = [
    "MCQ-4",
    "MCQ-5",
    "MULTI_SELECT",
    "FILL_BLANK",
    "TRUE_FALSE",
    "MATCHING",
    "CASE_STUDY",
]

TEMPLATE_SAMPLE_ROWS = {
    "MCQ-4": {
        "question_text": "Which MS Office app is used for spreadsheets?",
        "question_type": "MCQ-4",
        "option_a": "Word",
        "option_b": "Excel",
        "option_c": "PowerPoint",
        "option_d": "Access",
        "correct_answers": "B",
        "explanation": "Excel is used to create and manage spreadsheets.",
    },
    "MCQ-5": {
        "question_text": "Which shortcut saves a document in most MS Office apps?",
        "question_type": "MCQ-5",
        "option_a": "Ctrl+P",
        "option_b": "Ctrl+S",
        "option_c": "Ctrl+O",
        "option_d": "Ctrl+N",
        "option_e": "Ctrl+F",
        "correct_answers": "B",
        "explanation": "Ctrl+S saves the active file.",
    },
    "MULTI_SELECT": {
        "question_text": "Select MS Office applications.",
        "question_type": "MULTI_SELECT",
        "option_a": "Word",
        "option_b": "Excel",
        "option_c": "PowerPoint",
        "option_d": "Chrome",
        "option_e": "Photoshop",
        "correct_answers": "A,B,C",
        "explanation": "Word, Excel, and PowerPoint are Microsoft Office applications.",
    },
    "FILL_BLANK": {
        "question_text": "The MS Office app used for presentations is ____.",
        "question_type": "FILL_BLANK",
        "correct_answers": "PowerPoint, Microsoft PowerPoint",
        "explanation": "PowerPoint is used to create presentations.",
    },
    "TRUE_FALSE": {
        "question_text": "MS Excel is mainly used for spreadsheets.",
        "question_type": "TRUE_FALSE",
        "option_a": "True",
        "option_b": "False",
        "correct_answers": "True",
        "explanation": "Excel is a spreadsheet application.",
    },
    "MATCHING": {
        "question_text": "Match the MS Office app with its primary use.",
        "question_type": "MATCHING",
        "option_a": "Word = Documents",
        "option_b": "Excel = Spreadsheets",
        "option_c": "PowerPoint = Presentations",
        "option_d": "Access = Databases",
        "correct_answers": "Word-Documents; Excel-Spreadsheets; PowerPoint-Presentations; Access-Databases",
        "explanation": "Each pair maps the app to its main use.",
    },
    "CASE_STUDY": {
        "case_text": "A school wants to prepare a result sheet, calculate totals, and create charts.",
        "question_text": "Which MS Office application should the school use?",
        "question_type": "CASE_STUDY",
        "option_a": "Word",
        "option_b": "Excel",
        "option_c": "PowerPoint",
        "option_d": "Outlook",
        "correct_answers": "B",
        "explanation": "Excel supports calculations and charts.",
    },
}

TEMPLATE_INSTRUCTIONS = [
    {
        "question_type": "MCQ-4",
        "format": "option_a, option_b, option_c, option_d required. correct_answers must be A/B/C/D.",
    },
    {
        "question_type": "MCQ-5",
        "format": "option_a to option_e required. correct_answers must be A/B/C/D/E.",
    },
    {
        "question_type": "MULTI_SELECT",
        "format": "At least two options required. correct_answers must contain multiple letters like A,C.",
    },
    {
        "question_type": "FILL_BLANK",
        "format": "Options not required. correct_answers can be text or comma-separated acceptable answers.",
    },
    {
        "question_type": "TRUE_FALSE",
        "format": "Options optional. correct_answers must be True or False.",
    },
    {
        "question_type": "MATCHING",
        "format": "Use option_a, option_b, etc. for pairs. Example: option_a = Word = Documents. Add mapping in correct_answers.",
    },
    {
        "question_type": "CASE_STUDY",
        "format": "case_text is required. Options and correct_answers follow MCQ or multi-select pattern.",
    },
]


def _clean_excel_value(value):
    if pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _excel_datetime(value):
    if not value:
        return None
    return value.isoformat()


def _template_rows(question_types: List[str]):
    rows = []
    selected = question_types or TEMPLATE_QUESTION_TYPES
    for question_type in selected:
        normalized = str(question_type).strip().upper()
        if normalized not in TEMPLATE_SAMPLE_ROWS:
            continue
        row = {column: None for column in EXCEL_COLUMNS}
        row.update(
            {
                "subject": "Computer Fundamentals",
                "domain": "Computer Skills",
                "topic": "MS Office",
                "subtopic": "MS Excel",
                "difficulty": "Easy",
                "class_level": "Beginner",
                "skill": "Digital Literacy",
                "tags": "ms office,computer",
                "status": "Uploaded",
                "created_by": "Vipin",
            }
        )
        row.update(TEMPLATE_SAMPLE_ROWS[normalized])
        rows.append(row)
    return rows


def _filtered_questions(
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
):
    return crud.list_questions(
        db,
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
        limit=100000,
    )


def _question_records(rows):
    records = []
    for row in rows:
        records.append(
            {
                "id": row.id,
                "question_text": row.question_text,
                "case_text": row.case_text,
                "question_type": row.question_type,
                "option_a": row.option_a,
                "option_b": row.option_b,
                "option_c": row.option_c,
                "option_d": row.option_d,
                "option_e": row.option_e,
                "correct_answers": row.correct_answers or row.correct_answer,
                "explanation": row.explanation,
                "domain": row.domain,
                "subject": row.subject,
                "topic": row.topic,
                "subtopic": row.subtopic,
                "difficulty": row.difficulty,
                "class_level": row.class_level,
                "skill": row.skill,
                "tags": row.tags,
                "status": row.status,
                "created_by": row.created_by,
                "reviewed_by": row.reviewed_by,
                "assigned_to": row.assigned_to,
                "final_approved_by": row.final_approved_by,
                "is_locked": row.is_locked,
                "image_url": row.image_url,
                "created_at": _excel_datetime(row.created_at),
                "updated_at": _excel_datetime(row.updated_at),
            }
        )
    return records


def _filter_snapshot(**kwargs) -> dict:
    """Drop empties from a kwargs dict so the saved filters_json stays small."""
    snapshot = {}
    for key, value in kwargs.items():
        if value in (None, "", [], {}):
            continue
        snapshot[key] = value
    return snapshot


def _scope_question_filters(current_user, status, created_by, assigned_to):
    current_role = role_name(current_user)
    if current_role == "Reviewer":
        assigned_to = current_user.email
    elif current_role == "Author":
        created_by = current_user.email
    elif current_role == "Viewer" and not status:
        status = "Submitted"
    return status, created_by, assigned_to


def _paragraph(text):
    return escape(str(text or "-")).replace("\n", "<br/>")


def _local_image_path(image_url: Optional[str]):
    if not image_url:
        return None
    if image_url.startswith("/uploads/question_images/"):
        path = BACKEND_DIR / image_url.lstrip("/")
        return path if path.exists() else None
    return None


def _build_pdf_with_reportlab(records):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
        title="QuizMint Filtered Question Bank",
    )

    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    question_style = ParagraphStyle(
        "Question",
        parent=styles["Heading3"],
        textColor=colors.HexColor("#1e4c37"),
        spaceBefore=8,
        spaceAfter=6,
    )
    body_style = ParagraphStyle("Body", parent=styles["BodyText"], leading=15, spaceAfter=5)
    meta_style = ParagraphStyle("Meta", parent=styles["BodyText"], fontSize=9, leading=12, textColor=colors.HexColor("#475569"))

    story = [
        Paragraph("QuizMint Filtered Question Bank", title_style),
        Paragraph(f"Total questions: {len(records)}", meta_style),
        Spacer(1, 0.18 * inch),
    ]

    for index, item in enumerate(records, start=1):
        story.append(Paragraph(f"Question {index}:", question_style))
        if item.get("case_text"):
            story.append(Paragraph(f"<b>Case Text:</b> {_paragraph(item['case_text'])}", body_style))
        story.append(Paragraph(_paragraph(item["question_text"]), body_style))

        image_url = item.get("image_url")
        image_path = _local_image_path(image_url)
        if image_path:
            try:
                story.append(Image(str(image_path), width=2.4 * inch, height=1.6 * inch, kind="proportional"))
                story.append(Spacer(1, 0.08 * inch))
            except Exception:
                story.append(Paragraph(f"<b>Image URL:</b> {_paragraph(image_url)}", meta_style))
        elif image_url:
            story.append(Paragraph(f"<b>Image URL:</b> {_paragraph(image_url)}", meta_style))

        for letter in ["a", "b", "c", "d", "e"]:
            option = item.get(f"option_{letter}")
            if option:
                story.append(Paragraph(f"<b>{letter.upper()}.</b> {_paragraph(option)}", body_style))

        story.append(Paragraph(f"<b>Correct Answer:</b> {_paragraph(item.get('correct_answers'))}", body_style))
        if item.get("explanation"):
            story.append(Paragraph(f"<b>Explanation:</b> {_paragraph(item['explanation'])}", body_style))
        story.append(Paragraph(f"<b>Subject:</b> {_paragraph(item.get('subject'))}", meta_style))
        story.append(Paragraph(f"<b>Topic:</b> {_paragraph(item.get('topic'))}", meta_style))
        story.append(Paragraph(f"<b>Difficulty:</b> {_paragraph(item.get('difficulty'))}", meta_style))
        story.append(Paragraph(f"<b>Status:</b> {_paragraph(item.get('status'))}", meta_style))
        story.append(Spacer(1, 0.22 * inch))

        if index % 4 == 0 and index != len(records):
            story.append(PageBreak())

    doc.build(story)
    buffer.seek(0)
    return buffer


@router.post("", response_model=QuestionOut, status_code=201)
def create(
    payload: QuestionCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Author"])
    return crud.create_question(db, payload, user=current_user)


@router.post("/create", response_model=QuestionOut, status_code=201)
def create_alias(
    payload: QuestionCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return create(payload=payload, db=db, current_user=current_user)


@router.get("", response_model=List[QuestionOut])
def list_all(
    keyword: Optional[str] = Query(None, description="Search in question/case/explanation/tags"),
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
    question_ids: Optional[List[int]] = Query(None),
    skip: int = 0,
    limit: int = 500,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    status, created_by, assigned_to = _scope_question_filters(current_user, status, created_by, assigned_to)
    return crud.list_questions(
        db,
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
        skip=skip,
        limit=limit,
    )


@router.post("/upload-image")
async def upload_image(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(400, "Unsupported image format. Use .jpg, .jpeg, .png, or .webp")

    contents = await file.read()
    if not contents:
        raise HTTPException(400, "Image file is empty")
    if len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(400, "Image file is too large. Maximum size is 5 MB")

    filename = f"{uuid4().hex}{extension}"
    target = IMAGE_DIR / filename
    target.write_bytes(contents)

    return {"image_url": f"/uploads/question_images/{filename}"}


@router.post("/upload-excel")
async def upload_excel(
    file: UploadFile = File(...),
    uploaded_by: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Validate every row, then insert valid rows with status='Uploaded'.

    Rows land in the Upload Review queue. Admin chooses Keep (move to Draft)
    or Delete (hard remove) from there.
    """
    require_any_role(current_user, ["Super Admin", "Content Manager", "Author"])
    filename = file.filename or ""
    if not filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(400, "Please upload only .xlsx or .xls files")

    contents = await file.read()
    if not contents:
        raise HTTPException(400, "Excel file is empty")

    try:
        dataframe = pd.read_excel(io.BytesIO(contents))
    except Exception as exc:
        raise HTTPException(400, f"Could not read Excel file: {exc}")

    if dataframe.empty:
        raise HTTPException(400, "Excel file has no data rows")

    dataframe.columns = [str(column).strip().lower().replace(" ", "_") for column in dataframe.columns]
    missing = sorted(EXCEL_REQUIRED_COLUMNS - set(dataframe.columns))
    if missing:
        raise HTTPException(400, f"Missing required column(s): {', '.join(missing)}")

    batch_id = uuid4().hex
    valid_rows = []
    errors = []
    existing_texts = {
        (value or "").strip().lower()
        for (value,) in db.query(Question.question_text).all()
        if value
    }
    file_texts = set()

    for index, row in dataframe.iterrows():
        row_number = index + 2
        cleaned = {column: _clean_excel_value(row[column]) if column in dataframe.columns else None for column in EXCEL_COLUMNS}
        # Managers/Admins use Upload Review; Authors receive their uploads as own Drafts.
        cleaned["status"] = "Draft" if role_name(current_user) == "Author" else "Uploaded"
        cleaned["created_by"] = cleaned.get("created_by") or uploaded_by or current_user.email
        normalized_text = (cleaned.get("question_text") or "").strip().lower()
        if normalized_text in existing_texts or normalized_text in file_texts:
            errors.append({"row": row_number, "error": "Duplicate question_text detected"})
            continue
        file_texts.add(normalized_text)

        try:
            validate_question(cleaned)
            cleaned["upload_batch_id"] = batch_id
            valid_rows.append(cleaned)
        except HTTPException as exc:
            errors.append({"row": row_number, "error": exc.detail})
        except Exception as exc:
            errors.append({"row": row_number, "error": str(exc)})

    if errors:
        db.rollback()
        return {
            "validation_failed": True,
            "message": "No rows were inserted because the Excel file has validation errors.",
            "total_rows": int(len(dataframe)),
            "successfully_inserted_rows": 0,
            "inserted": 0,
            "failed_rows": len(errors),
            "failed": len(errors),
            "errors": errors,
            "upload_batch_id": None,
        }

    for cleaned in valid_rows:
        db.add(Question(**cleaned))
    if valid_rows:
        crud.log_audit(
            db,
            action="questions.upload",
            entity_type="upload_batch",
            user=current_user,
            new_value={"upload_batch_id": batch_id, "inserted": len(valid_rows)},
        )
        db.commit()

    return {
        "validation_failed": False,
        "message": (
            f"{len(valid_rows)} question(s) saved as Draft."
            if role_name(current_user) == "Author"
            else f"{len(valid_rows)} question(s) sent to Upload Review."
        ),
        "total_rows": int(len(dataframe)),
        "successfully_inserted_rows": len(valid_rows),
        "inserted": len(valid_rows),
        "failed_rows": 0,
        "failed": 0,
        "errors": [],
        "upload_batch_id": batch_id,
        "uploaded_by": uploaded_by,
    }


@router.post("/upload")
async def upload_alias(
    file: UploadFile = File(...),
    uploaded_by: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await upload_excel(file=file, uploaded_by=uploaded_by, db=db, current_user=current_user)


@router.get("/template/excel")
def download_excel_template(question_types: Optional[List[str]] = Query(default=None)):
    rows = _template_rows(question_types or [])
    if not rows:
        raise HTTPException(400, "Select at least one valid question type for the template")

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame(rows, columns=EXCEL_COLUMNS).to_excel(writer, index=False, sheet_name="Upload_Template")
        pd.DataFrame(TEMPLATE_INSTRUCTIONS).to_excel(writer, index=False, sheet_name="Instructions")

        workbook = writer.book
        template_sheet = writer.sheets["Upload_Template"]
        instructions_sheet = writer.sheets["Instructions"]

        for sheet in [template_sheet, instructions_sheet]:
            for column_cells in sheet.columns:
                max_length = max(len(str(cell.value or "")) for cell in column_cells)
                sheet.column_dimensions[column_cells[0].column_letter].width = min(max(max_length + 2, 14), 42)

        template_sheet.freeze_panes = "A2"
        instructions_sheet.freeze_panes = "A2"
        workbook.active = workbook.sheetnames.index("Upload_Template")

    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="quizmint_upload_template.xlsx"'},
    )


@router.get("/export/excel")
def export_excel(
    keyword: Optional[str] = Query(None),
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
    question_ids: Optional[List[int]] = Query(None),
    exported_by: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    rows = _filtered_questions(
        db,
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
    records = _question_records(rows)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame(records, columns=EXPORT_COLUMNS).to_excel(writer, index=False, sheet_name="Questions")
    buffer.seek(0)

    crud.log_download(
        db,
        file_format="excel",
        question_count=len(records),
        filters=_filter_snapshot(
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
        ),
        exported_by=exported_by,
    )

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="quizmint_questions.xlsx"'},
    )


@router.get("/export-excel", include_in_schema=False)
def export_excel_legacy(
    keyword: Optional[str] = Query(None),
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
    question_ids: Optional[List[int]] = Query(None),
    exported_by: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return export_excel(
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
        exported_by=exported_by,
        db=db,
    )


@router.get("/export/pdf")
def export_pdf(
    keyword: Optional[str] = Query(None),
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
    question_ids: Optional[List[int]] = Query(None),
    exported_by: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    rows = _filtered_questions(
        db,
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
    records = _question_records(rows)
    pdf_buffer = _build_pdf_with_reportlab(records)

    crud.log_download(
        db,
        file_format="pdf",
        question_count=len(records),
        filters=_filter_snapshot(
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
        ),
        exported_by=exported_by,
    )

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="quizmint_questions.pdf"'},
    )


@router.get("/export-pdf", include_in_schema=False)
def export_pdf_legacy(
    keyword: Optional[str] = Query(None),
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
    question_ids: Optional[List[int]] = Query(None),
    exported_by: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return export_pdf(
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
        exported_by=exported_by,
        db=db,
    )


@router.get("/downloads", response_model=List[DownloadLogOut])
def list_downloads(
    limit: int = 200,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return crud.list_downloads(db, limit=limit)


@router.get("/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(
    keyword: Optional[str] = Query(None),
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
    question_ids: Optional[List[int]] = Query(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return crud.dashboard_summary(
        db,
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


@router.get("/powerbi/analytics")
def powerbi_analytics(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return crud.powerbi_analytics(db)


@router.patch("/bulk-status", response_model=BulkStatusResponse)
def bulk_status(
    payload: BulkStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Content Manager"])
    return crud.bulk_change_status(
        db,
        question_ids=payload.question_ids,
        new_status=payload.new_status,
        reviewed_by=payload.reviewed_by,
        moved_by=payload.moved_by,
        comment=payload.comment,
    )


def _actor_from_payload(payload):
    return payload.moved_by or payload.reviewed_by


@router.get("/my-created", response_model=List[QuestionOut])
def my_created(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return crud.list_questions(db, created_by=current_user.email, limit=100000)


@router.get("/my-assigned", response_model=List[QuestionOut])
def my_assigned(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return crud.list_questions(db, assigned_to=current_user.email, limit=100000)


@router.post("/submit-for-review", response_model=QuestionOut)
def submit_for_review(
    payload: QuestionActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Author"])
    question = crud.submit_for_review(db, payload.question_id, user=current_user, comment=payload.comment)
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/assign-reviewer", response_model=QuestionOut)
def assign_reviewer(
    payload: AssignReviewerRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Content Manager"])
    question = crud.assign_reviewer(
        db,
        payload.question_id,
        assigned_to=payload.assigned_to,
        user=current_user,
        comment=payload.comment,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/start-review", response_model=QuestionOut)
def start_review(
    payload: QuestionActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    question = crud.start_review(db, payload.question_id, user=current_user, comment=payload.comment)
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/review", response_model=QuestionOut)
def review(
    payload: ReviewActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    question = crud.review_question(
        db,
        payload.question_id,
        payload.action,
        user=current_user,
        comment=payload.comment,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/final-submit", response_model=QuestionOut)
def final_submit(
    payload: QuestionActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "QA Lead"])
    question = crud.final_submit_question(db, payload.question_id, user=current_user, comment=payload.comment)
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/approve", response_model=QuestionOut)
def approve(
    payload: StatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    question = crud.approve_question(
        db,
        payload.question_id,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/reject", response_model=QuestionOut)
def reject(
    payload: StatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    question = crud.reject_question(
        db,
        payload.question_id,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/submit", response_model=QuestionOut)
def submit(
    payload: StatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "QA Lead"])
    question = crud.submit_question(
        db,
        payload.question_id,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/send-back", response_model=QuestionOut)
def send_back(
    payload: StatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer", "QA Lead"])
    question = crud.send_back_question(
        db,
        payload.question_id,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/mark-duplicate", response_model=QuestionOut)
def mark_duplicate(
    payload: QuestionActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    question = crud.mark_duplicate_question(db, payload.question_id, user=current_user, comment=payload.comment)
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.post("/delete")
def delete_via_post(
    payload: QuestionActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin"])
    ok = crud.delete_question(db, payload.question_id, user=current_user)
    if not ok:
        raise HTTPException(404, "Question not found")
    return {"message": f"Question {payload.question_id} deleted"}


@router.post("/bulk-approve", response_model=BulkStatusResponse)
def bulk_approve(
    payload: BulkStatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    return crud.bulk_approve_questions(
        db,
        question_ids=payload.question_ids,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )


@router.post("/bulk-submit", response_model=BulkStatusResponse)
def bulk_submit(
    payload: BulkStatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "QA Lead"])
    return crud.bulk_submit_questions(
        db,
        question_ids=payload.question_ids,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )


@router.post("/bulk-reject", response_model=BulkStatusResponse)
def bulk_reject(
    payload: BulkStatusActionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Reviewer"])
    return crud.bulk_reject_questions(
        db,
        question_ids=payload.question_ids,
        reviewed_by=payload.reviewed_by,
        moved_by=_actor_from_payload(payload),
        comment=payload.comment,
        user=current_user,
    )


@router.post("/bulk-assign", response_model=BulkStatusResponse)
def bulk_assign(
    payload: BulkAssignRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin", "Content Manager"])
    return crud.bulk_assign_questions(
        db,
        question_ids=payload.question_ids,
        assigned_to=payload.assigned_to,
        user=current_user,
        comment=payload.comment,
    )


@router.delete("/bulk-delete", response_model=BulkDeleteResponse)
def bulk_delete(
    payload: BulkDeleteRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin"])
    # crud.bulk_delete_questions defaults to DELETABLE_STATUSES = {Uploaded, Draft, Rejected}.
    return crud.bulk_delete_questions(db, question_ids=payload.question_ids)


@router.get("/{question_id}", response_model=QuestionOut)
def get_one(
    question_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    question = crud.get_question(db, question_id)
    if not question:
        raise HTTPException(404, "Question not found")
    current_role = role_name(current_user)
    if current_role == "Reviewer" and question.assigned_to != current_user.email:
        raise HTTPException(403, "Reviewer can only see assigned questions")
    if current_role == "Author" and question.created_by != current_user.email:
        raise HTTPException(403, "Author can only see own questions")
    if current_role == "Viewer" and question.status not in {"Approved", "Submitted", "Locked"}:
        raise HTTPException(403, "Viewer can see only approved/submitted question bank")
    return question


@router.put("/{question_id}", response_model=QuestionOut)
def update(
    question_id: int,
    payload: QuestionUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    existing = crud.get_question(db, question_id)
    if not existing:
        raise HTTPException(404, "Question not found")
    current_role = role_name(current_user)
    if current_role == "Author":
        if existing.created_by != current_user.email or existing.status not in {"Draft", "Sent Back"}:
            raise HTTPException(403, "Authors can edit only their own Draft or Sent Back questions")
    elif current_role not in {"Super Admin"}:
        raise HTTPException(403, "Only Super Admin or owning Author can edit questions")
    question = crud.update_question(db, question_id, payload, user=current_user)
    if not question:
        raise HTTPException(404, "Question not found")
    return question


@router.delete("/{question_id}")
def remove(
    question_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin"])
    ok = crud.delete_question(db, question_id, user=current_user)
    if not ok:
        raise HTTPException(404, "Question not found")
    return {"message": f"Question {question_id} deleted"}


@router.patch("/{question_id}/status", response_model=QuestionOut)
def change_status(
    question_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    require_any_role(current_user, ["Super Admin"])
    question = crud.change_status(
        db,
        question_id,
        payload.status,
        payload.reviewed_by,
        payload.moved_by,
        payload.comment,
    )
    if not question:
        raise HTTPException(404, "Question not found")
    return question
