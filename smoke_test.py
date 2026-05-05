"""End-to-end smoke test for the Question Bank Engine.

Runs the FastAPI app against an in-memory SQLite database so we can exercise:
  - /upload-excel  -> rows land as Uploaded with a batch_id
  - /bulk-status   -> Uploaded -> Draft (Keep)
  - /bulk-delete   -> works for Uploaded/Draft/Rejected, blocked for Approved/Submitted
  - /export/excel  -> creates a downloads row
  - /downloads     -> lists the audit rows
"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

# --- Force SQLite for the test ----------------------------------------------
import database
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
database.DATABASE_URL = "sqlite:///:memory:"
from sqlalchemy.pool import StaticPool
database.engine = create_engine(
    database.DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=database.engine)

# Important: import models AFTER patching so they bind to the new engine via Base.
import models  # noqa: F401
database.Base.metadata.create_all(bind=database.engine)

# --- Build the app ---------------------------------------------------------
from fastapi import FastAPI
from fastapi.testclient import TestClient
from routes import questions as questions_routes

app = FastAPI()
app.include_router(questions_routes.router)
client = TestClient(app)

import pandas as pd

def banner(msg):
    print(f"\n=== {msg} ===")

# --- 1. Build a small Excel in memory --------------------------------------
banner("1. Build Excel and upload")
df = pd.DataFrame([
    {
        "question_text": "Which Office app is for spreadsheets?",
        "question_type": "MCQ-4",
        "option_a": "Word", "option_b": "Excel",
        "option_c": "PowerPoint", "option_d": "Access",
        "correct_answers": "B",
        "subject": "Computer Fundamentals",
        "difficulty": "Easy",
        "created_by": "Vipin",
        "domain": "Computer Skills", "topic": "MS Office", "subtopic": "MS Excel",
        "skill": "Digital Literacy", "class_level": "Beginner",
    },
    {
        "question_text": "MS Excel is mainly used for spreadsheets.",
        "question_type": "TRUE_FALSE",
        "correct_answers": "True",
        "subject": "Computer Fundamentals",
        "difficulty": "Easy",
        "created_by": "Vipin",
        "domain": "Computer Skills", "topic": "MS Office", "subtopic": "MS Excel",
    },
    {
        "question_text": "The MS Office app for presentations is ____.",
        "question_type": "FILL_BLANK",
        "correct_answers": "PowerPoint",
        "subject": "Computer Fundamentals",
        "difficulty": "Easy",
        "created_by": "Vipin",
    },
])
buf = io.BytesIO()
df.to_excel(buf, index=False)
buf.seek(0)
res = client.post("/questions/upload-excel", files={"file": ("test.xlsx", buf.getvalue(), "application/vnd.ms-excel")})
print("status_code:", res.status_code)
data = res.json()
print("response:", {k: v for k, v in data.items() if k != "errors"})
assert res.status_code == 200, data
assert data["inserted"] == 3
batch_id = data["upload_batch_id"]
print("batch_id:", batch_id)

# --- 2. List Uploaded ------------------------------------------------------
banner("2. List Uploaded")
res = client.get("/questions", params={"status": "Uploaded"})
uploaded = res.json()
print(f"{len(uploaded)} questions in Upload Review")
ids = [q["id"] for q in uploaded]
assert all(q["status"] == "Uploaded" for q in uploaded)
assert all(q["upload_batch_id"] == batch_id for q in uploaded)

# --- 3. Keep two, Delete one ----------------------------------------------
banner("3. Keep 2 (->Draft), Delete 1")
keep_ids = ids[:2]
delete_ids = ids[2:]
res = client.patch("/questions/bulk-status", json={
    "question_ids": keep_ids, "new_status": "Draft", "reviewed_by": "Vipin"
})
print("Keep result:", res.json())
res = client.request("DELETE", "/questions/bulk-delete", json={"question_ids": delete_ids})
print("Delete result:", res.json())

# --- 4. Verify Drafts now ---------------------------------------------------
banner("4. Drafts now")
res = client.get("/questions", params={"status": "Draft"})
drafts = res.json()
print(f"{len(drafts)} draft questions")
assert len(drafts) == 2

# --- 5. Approve one, Reject one --------------------------------------------
banner("5. Draft -> Approved + Rejected")
approve_id = drafts[0]["id"]
reject_id = drafts[1]["id"]
res = client.patch(f"/questions/{approve_id}/status", json={"status": "Approved", "reviewed_by": "Vipin"})
print("Approve:", res.status_code, res.json()["status"])
res = client.patch(f"/questions/{reject_id}/status", json={"status": "Rejected", "reviewed_by": "Vipin"})
print("Reject:", res.status_code, res.json()["status"])

# --- 6. Approved -> Submitted (final) ---------------------------------------
banner("6. Approved -> Submitted")
res = client.patch(f"/questions/{approve_id}/status", json={"status": "Submitted", "reviewed_by": "Vipin"})
print("Submit:", res.status_code, res.json()["status"])

# --- 7. Delete protection on Submitted/Approved -----------------------------
banner("7. Delete protection")
# Make a fresh approved row for the delete test (the previous one is now Submitted)
client.post("/questions", json={
    "question_text": "Test", "question_type": "MCQ-4",
    "option_a": "a", "option_b": "b", "option_c": "c", "option_d": "d",
    "correct_answers": "A", "subject": "x", "difficulty": "Easy", "created_by": "Vipin",
    "status": "Draft",
})
fresh = client.get("/questions", params={"status": "Draft"}).json()
fresh_id = [q["id"] for q in fresh if q["question_text"] == "Test"][0]
client.patch(f"/questions/{fresh_id}/status", json={"status": "Approved"})

# Try direct delete of Approved
res = client.delete(f"/questions/{fresh_id}")
print("Delete Approved (single):", res.status_code, res.json())
assert res.status_code == 400

# Try bulk delete of Approved + Submitted
res = client.request("DELETE", "/questions/bulk-delete", json={"question_ids": [fresh_id, approve_id]})
print("Bulk delete Approved+Submitted:", res.json())
assert res.json()["deleted_count"] == 0
assert len(res.json()["failed_items"]) == 2

# Delete Rejected (allowed)
res = client.delete(f"/questions/{reject_id}")
print("Delete Rejected (single):", res.status_code, res.json())
assert res.status_code == 200

# --- 8. Export logs a download ---------------------------------------------
banner("8. Export Excel + PDF logs downloads")
res = client.get("/questions/export/excel", params={"exported_by": "Vipin"})
print("Excel export status:", res.status_code, "bytes:", len(res.content))
res = client.get("/questions/export/pdf", params={"exported_by": "Vipin", "status": "Submitted"})
print("PDF export status:", res.status_code, "bytes:", len(res.content))

res = client.get("/questions/downloads")
logs = res.json()
print(f"{len(logs)} download log entries:")
for log in logs:
    print(f"  - {log['file_format']:5s} count={log['question_count']} by={log['exported_by']} filters={log['filters_json']}")

# --- 9. Dashboard summary contains uploaded bucket --------------------------
banner("9. Dashboard summary buckets")
res = client.get("/questions/dashboard/summary")
summary = res.json()
print("Overall:", summary["overall"])
assert "uploaded" in summary["overall"]

print("\nALL TESTS PASSED")
