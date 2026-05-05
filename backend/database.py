"""
database.py
-----------
Connects the FastAPI app to PostgreSQL using SQLAlchemy.

Change DATABASE_URL below to match your PostgreSQL setup.
Format: postgresql://USERNAME:PASSWORD@HOST:PORT/DATABASE_NAME
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# ---- EDIT THESE 4 VALUES TO MATCH YOUR LOCAL POSTGRES ----
DB_USER = "postgres"
DB_PASSWORD = "admin123"        # <-- set your real pgAdmin password
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "quizmint_db"
# ----------------------------------------------------------

DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# The engine is the low-level connection to PostgreSQL.
engine = create_engine(DATABASE_URL, echo=False)

# Each API request gets its own session (a short-lived DB conversation).
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# All ORM models inherit from Base. SQLAlchemy uses Base.metadata to create tables.
Base = declarative_base()


def get_db():
    """
    FastAPI dependency. Yields a database session and always closes it,
    even if the route raises an error.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
