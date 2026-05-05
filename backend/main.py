"""
main.py
-------
FastAPI app entry point for QuizMint Question Bank Engine.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import models  # noqa: F401 - registers SQLAlchemy models
from database import Base, engine
from database import SessionLocal
from routes import auth, dashboard, questions, users
from schema_migrations import ensure_schema
from security import ensure_security_seed

BASE_DIR = Path(__file__).resolve().parent
QUESTION_IMAGE_DIR = BASE_DIR / "uploads" / "question_images"
QUESTION_IMAGE_DIR.mkdir(parents=True, exist_ok=True)

Base.metadata.create_all(bind=engine)
ensure_schema(engine)
with SessionLocal() as seed_db:
    ensure_security_seed(seed_db)

app = FastAPI(
    title="QuizMint - Question Bank Engine",
    version="2.0.0",
    description="Question bank with Excel validation, image support, review workflow, bulk actions, and dashboard analytics.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount(
    "/uploads/question_images",
    StaticFiles(directory=str(QUESTION_IMAGE_DIR)),
    name="question_images",
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(questions.router)
app.include_router(dashboard.router)


@app.get("/")
def root():
    return {"app": "QuizMint Question Bank", "status": "ok", "docs": "/docs"}
