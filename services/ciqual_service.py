"""Functions for querying the local CIQUAL SQLite store.

Only one public function is needed: ``search_ciqual_by_keyword``. It
performs a case‑insensitive ``ilike`` search on ``CiqualEntry.name_fr``
and returns a list of matching ORM objects.
"""

from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session
from sqlalchemy import func

from database import CiqualEntry


def search_ciqual_by_keyword(db: Session, keyword: str, limit: int = 5) -> List[CiqualEntry]:
    """Return up to *limit* CIQUAL entries whose French name contains *keyword*.

    The search is case‑insensitive and uses ``ilike`` so it works on all
    supported database backends, not just SQLite.
    """
    pattern = f"%{keyword}%"
    return (
        db.query(CiqualEntry)
        .filter(CiqualEntry.name_fr.ilike(pattern))
        .limit(limit)
        .all()
    )
