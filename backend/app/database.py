"""
Database configuration for Twiggy Genie.
Uses SQLite locally; set DATABASE_URL env var for production (e.g. PostgreSQL).
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Load .env from project root (two levels up from backend/app/database.py)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(_PROJECT_ROOT / ".env")

# Read from environment; default to SQLite in project root
_DEFAULT_DB = f"sqlite:///{(_PROJECT_ROOT / 'twiggy_genie.db').as_posix()}"
DATABASE_URL = os.getenv("DATABASE_URL", _DEFAULT_DB)

# Ensure the parent directory exists for SQLite file databases (e.g. Render persistent disk at /var/data)
if DATABASE_URL.startswith("sqlite") and ":///" in DATABASE_URL:
    _sqlite_path = DATABASE_URL.split("///", 1)[-1]
    if _sqlite_path and not _sqlite_path.startswith(":memory:"):
        os.makedirs(os.path.dirname(_sqlite_path) or ".", exist_ok=True)

# Normalize Heroku/Render style postgres:// URLs if present
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# SQLite needs connect_args; other DBs do not
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,  # Set True to log all SQL queries during development
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """
    FastAPI dependency that yields a database session.
    Always closes the session after the request finishes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
