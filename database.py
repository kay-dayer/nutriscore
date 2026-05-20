"""PostgreSQL + SQLAlchemy setup for CIQUAL data storage.

The connection URL is taken from the ``DATABASE_URL`` environment
variable. A fallback to a local development database is provided.
"""

from __future__ import annotations

import os
import sqlalchemy
from sqlalchemy import Column, Float, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from pathlib import Path

# ------------------------------------------------------------
# Connection configuration
# ------------------------------------------------------------
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg2://nutri_user:nutri_pass@localhost/nutri_db"
)

engine = sqlalchemy.create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

# ------------------------------------------------------------
# ORM model
# ------------------------------------------------------------
class CiqualEntry(Base):
    """ORM model representing a CIQUAL food item."""

    __tablename__ = "ciqual_entries"

    ciqual_code = Column(String, primary_key=True, index=True)
    name_fr = Column(String, nullable=False)
    kcal = Column(Float, nullable=True)
    protein = Column(Float, nullable=True)
    carbs = Column(Float, nullable=True)
    fat = Column(Float, nullable=True)
    fiber = Column(Float, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<CiqualEntry(code={self.ciqual_code!r}, name_fr={self.name_fr!r})>"
        )


def init_db() -> None:
    """Create all tables. Call once at application startup."""
    Base.metadata.create_all(bind=engine)

