# QuizMint — Question Bank Engine

FastAPI + PostgreSQL + React (Vite). A complete authoring and review pipeline for
MCQ-4, MCQ-5, Multi-Select, Fill-in-the-Blank, True/False, Matching, and Case Study
questions, with Excel upload/export, image support, live analytics, an Upload Review
staging step, and a download audit log.

---

## 1. Workflow

```
   Excel upload
        │
        ▼
  [ Uploaded ]  ── Keep ──▶ [ Draft ] ── Approve ──▶ [ Approved ] ── Submit ──▶ [ Submitted (final) ]
        │                       │
        │                       └── Reject ──▶ [ Rejected ]
        │
        └── Delete (permanent)
```

- **Uploaded** rows live in *Upload Review*. Admin can **Keep** (move to Draft) or **Delete** (hard remove).
- **Draft** rows can be edited, approved, rejected, or deleted.
- **Approved** rows can be **Submitted** as the final commit. They cannot be deleted.
- **Submitted** is the final state. Rows are read-only and cannot be deleted.
- **Rejected** rows are terminal but can still be edited or deleted.

### Delete protection rules

| Status     | Hard delete allowed? |
| ---------- | -------------------- |
| Uploaded   | ✅ yes               |
| Draft      | ✅ yes               |
| Rejected   | ✅ yes               |
| Approved   | ❌ blocked           |
| Submitted  | ❌ blocked (final)   |

---

## 2. Folder Structure

```
quizmint/
├─ backend/
│  ├─ main.py                    FastAPI app + CORS + static images
│  ├─ database.py                SQLAlchemy engine, SessionLocal, Base
│  ├─ models.py                  Question + Download tables
│  ├─ schemas.py                 Pydantic request/response models
│  ├─ crud.py                    DB queries, aggregations, download log
│  ├─ validators.py              Question-shape rules + state machine
│  ├─ database_update.sql        One-shot migration script
│  ├─ requirements.txt
│  └─ routes/
│     ├─ __init__.py
│     └─ questions.py            All API endpoints
└─ frontend/
   ├─ index.html
   ├─ package.json
   ├─ vite.config.js
   └─ src/
      ├─ main.jsx
      ├─ App.jsx                 Tabs: Dashboard, Power BI, Question Bank,
      │                            Add Question, Excel Upload, Upload Review,
      │                            Draft, Approved, Submitted, Rejected,
      │                            Download History
      ├─ App.css
      ├─ api/questionApi.js
      └─ components/
         ├─ Dashboard.jsx
         ├─ ExcelUpload.jsx
         ├─ UploadReview.jsx          (NEW)
         ├─ QuestionTable.jsx
         ├─ DraftQuestions.jsx
         ├─ ApprovedQuestions.jsx
         ├─ SubmittedQuestions.jsx
         ├─ RejectedQuestions.jsx
         ├─ QuestionBank.jsx          (now with row checkboxes)
         ├─ DownloadHistory.jsx       (NEW)
         ├─ QuestionForm.jsx
         ├─ ViewQuestionModal.jsx
         └─ PowerBIAnalytics.jsx
```

---

## 3. Database setup

```bash
# inside Postgres
CREATE DATABASE quizmint_db;

# run the migration once
psql -U postgres -d quizmint_db -f backend/database_update.sql
```

The migration is idempotent. It adds:
- `questions.upload_batch_id` (groups every Excel upload)
- `downloads` table (audit log for Excel/PDF exports)

If you previously had questions in the old "Submitted" mid-state, uncomment the
optional `UPDATE` statement at the bottom of `database_update.sql` to move them
back to `Draft` so reviewers can re-process them under the new rules.

---

## 4. Running the backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Configuration lives in `backend/database.py` (DB user, password, host, port, name).

---

## 5. Running the frontend

```bash
cd frontend
npm install
npm run dev
```

Opens on http://localhost:5173 and talks to the API at http://localhost:8000.

---

## 6. Tabs at a glance

| Tab                  | What it does                                                             |
| -------------------- | ------------------------------------------------------------------------ |
| Operational Dashboard| Live KPIs, status strip, donut, drill-down, bulk move actions.           |
| Power BI Analytics   | Org-wide stats: monthly uploads, reviewer productivity, status mix.      |
| Question Bank        | Filterable master list with row checkboxes and **Export Selected**.      |
| Add Question         | Manual create/edit form for any question type.                           |
| Excel Upload         | Template builder + upload. Successful rows go to **Upload Review**.      |
| Upload Review        | Per-batch checklist. **Keep** → Draft, **Delete** removes permanently.   |
| Draft Questions      | Approve / Reject / Edit / Delete in bulk.                                |
| Approved Questions   | **Submit (Final)**. No delete.                                           |
| Submitted Questions  | Read-only final bank. No delete.                                         |
| Rejected Questions   | Edit or Delete permanently.                                              |
| Download History     | Audit log of every Excel/PDF export (timestamp, filters, count).         |

---

## 7. Excel upload format

Required columns:
`question_text, question_type, correct_answers, subject, difficulty, created_by`.

Optional columns:
`case_text, image_url, option_a..option_e, correct_answer, explanation, domain,
topic, subtopic, class_level, skill, tags, status, reviewed_by`.

Upload behavior:
- Every row that passes validation is inserted with `status = "Uploaded"`.
- All rows from the same upload share an `upload_batch_id` so Upload Review can
  group them.
- If any row fails validation, **no rows** are inserted and the response lists
  every row error.

---

## 8. API endpoints

```
GET    /questions                      List/filter (supports question_ids[], upload_batch_id, status, etc.)
GET    /questions/{id}                 Single question
POST   /questions                      Create one (defaults to Draft)
PUT    /questions/{id}                 Update one (validates state transition if status changes)
DELETE /questions/{id}                 Hard delete (400 if status is Approved/Submitted)
PATCH  /questions/{id}/status          Single transition with reviewed_by
PATCH  /questions/bulk-status          Bulk transition. Returns updated_count + failed_items.
DELETE /questions/bulk-delete          Bulk hard delete. Approved/Submitted blocked.

POST   /questions/upload-image
POST   /questions/upload-excel         Inserts as Uploaded with upload_batch_id

GET    /questions/template/excel       Multi-type template with Instructions sheet
GET    /questions/export/excel         Logs to downloads table; supports question_ids[]
GET    /questions/export/pdf           Logs to downloads table; supports question_ids[]
GET    /questions/downloads            Most recent export audit rows

GET    /questions/dashboard/summary    Live analytics, includes uploaded bucket
GET    /questions/powerbi/analytics    Org-wide analytics
```

---

## 9. Quick smoke test

After you wire the project up, you can run the included smoke test against an
in-memory SQLite database to confirm the workflow rules are intact:

```bash
python3 smoke_test.py
```

The script exercises Excel upload → Keep → Approve → Submit → delete-protection
checks → exports → download log, and prints `ALL TESTS PASSED` on success.
