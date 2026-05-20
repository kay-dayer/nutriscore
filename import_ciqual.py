"""Utility script to bulk‑import a local CIQUAL CSV into PostgreSQL.

Usage:
    python import_ciqual.py <path/to/ciqual.csv>

The CSV must have the columns:
``ciqual_code, name_fr, kcal, protein, carbs, fat, fiber``.
Missing numeric values are stored as ``NULL``.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from sqlalchemy.orm import sessionmaker

from database import CiqualEntry, engine, init_db


def load_csv_to_db(csv_path: Path, batch_size: int = 1000):
    """Read *csv_path* and insert rows into the PostgreSQL DB.

    Rows are inserted in batches for efficiency.
    """
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = SessionLocal()
    try:
        with csv_path.open(newline="") as f:
            reader = csv.DictReader(f)
            objs = []
            for row in reader:
                obj = CiqualEntry(
                    ciqual_code=row.get("ciqual_code", ""),
                    name_fr=row.get("name_fr", ""),
                    kcal=_to_float(row.get("kcal")),
                    protein=_to_float(row.get("protein")),
                    carbs=_to_float(row.get("carbs")),
                    fat=_to_float(row.get("fat")),
                    fiber=_to_float(row.get("fiber")),
                )
                objs.append(obj)
                if len(objs) >= batch_size:
                    session.bulk_save_objects(objs)
                    session.commit()
                    objs = []
            if objs:
                session.bulk_save_objects(objs)
                session.commit()
    finally:
        session.close()


def _to_float(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def main():
    if len(sys.argv) != 2:
        print("Usage: python import_ciqual.py <csv_file>")
        sys.exit(1)
    csv_file = Path(sys.argv[1])
    if not csv_file.exists():
        print(f"File not found: {csv_file}")
        sys.exit(1)
    init_db()
    load_csv_to_db(csv_file)
    print("Import completed.")


if __name__ == "__main__":
    main()

