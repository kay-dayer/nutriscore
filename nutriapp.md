# Nutri‑app – Project Recap

This document summarizes the work completed today. The application is a
back‑end service thacant lets a catering user enter a recipe, get
ingredient suggestions from CIQUAL and Open Food Facts (OFF), and
calculate macro‑nutrient totals.

## 1. Current Project Stack
* **FastAPI** – HTTP framework for building the API.
* **PostgreSQL** – relational database for CIQUAL data.
* **SQLAlchemy** – ORM used to interact with the database.

## 2. Architecture & Files
```
Nutri‑app/
├── database.py          # PostgreSQL setup + CiqualEntry model
├── models.py            # Pydantic schemas for recipes & ingredients
├── main.py              # FastAPI application (endpoints + helpers)
├── import_ciqual.py     # Utility to bulk‑import CIQUAL CSV into DB
└── services/
    ├── __init__.py
    ├── ciqual_service.py   # CIQUAL search service
    └── off_service.py      # OFF search service
```

## 3. Implemented Flow
1. **Pre‑parse stage** – `POST /recipes/pre-parse`
   * Accepts a raw `RecipeCreate` payload.
   * For each ingredient, queries CIQUAL (up to 3 results) and OFF (up to 3).
   * Returns a status field:
     * `exact_match` – an exact name match was found.
     * `multiple_choices` – several possible matches.
     * `not_found` – no matches in either source.
   * The response payload is a list of ingredients with suggestions.

2. **Analysis stage** – `POST /recipes/analyze`
   * After the user validates/chooses a specific ingredient, the
     endpoint calculates the total macro‑nutrients for the whole batch
     and the per‑serving values.

## 4. Next Steps
1. Install missing runtime dependencies:
   ```bash
   pip install uvicorn[standard] psycopg2-binary
   ```
2. Run the CIQUAL import script against the CSV data:
   ```bash
   python import_ciqual.py path/to/ciqual.csv
   ```
3. Spin up the server and test the endpoints:
   ```bash
   uvicorn main:app --reload
   ```

With the database populated, the API will now be ready for the front‑end
to consume.

## 5. Next Steps for Next Session
* Boot up a React front‑end using Vite + Tailwind.
* Build a recipe entry form that accepts ingredients, weights, and servings.
* Hook the form up to the FastAPI `POST /recipes/pre-parse` endpoint
  to present ingredient suggestions and validation options.
