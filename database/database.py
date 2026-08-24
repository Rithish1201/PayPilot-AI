"""Database engine, session management, and initialization."""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from database.models import Base

# Database URL from environment or default file
DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "paypilot.db")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
engine = create_engine(DATABASE_URL, echo=False, connect_args=connect_args)
SessionLocal = scoped_session(sessionmaker(bind=engine))


def init_db():
    """Create all tables."""
    Base.metadata.create_all(engine)


def get_session():
    """Get a new database session."""
    return SessionLocal()


def close_session():
    """Remove the current scoped session."""
    SessionLocal.remove()
