# Nutri‑app – Master Handover Documentation

The application lets a catering user enter a recipe with ingredients, matches
ingredient suggestions from CIQUAL and Open Food Facts (OFF), and
calculate macro‑nutrient totals and calculating energy content or value of the whole recipe.

  ———

  ## 1. Project Summary

  | Item | Details |
  |------|---------|
  | Name | Nutri‑app |
  | Goal | Web service for calculating Kilocalories (kcal), Kilojoules (kJ) and macronutrients for
  institutional/collective catering (schools, health‑care, etc.). The API works on a global batch and divides
  the totals by the number of servings. |
  | Core Features | • Pre‑parse – ingredient‑to‑suggestion mapping (CIQUAL + Open Food Facts).  <br>• Scaling –
  formulae based on 100 g database standards.  <br>• Dual energy – kcal / kJ are stored natively; no generic
  conversion multiplier.  <br>• Human validation – bulk or row‑by‑row confirmation for unmatched ingredients. |
  | Target Audience | Collective‑catering chefs, nutritionists, quality managers. |

  ———

  ## 2. Tech Stack & Constraints

  | Layer | Technology | Why |
  |-------|------------|-----|
  | API | Python 3.11, FastAPI | Async, auto‑docs, dependency injection |
  | ORM | SQLAlchemy + psycopg2‑binary | PostgreSQL native, bulk‑save capability |
  | Data validation | Pydantic v2 | Zero‑copy parsing & validation |
  | HTTP client | urllib.request | Strict constraint: no third‑party HTTP frameworks |
  | Server | Uvicorn | ASGI server (dev: uvicorn main:app --reload) |

  ———

  ## 3. Architecture & Data Flow

  ┌─────────────┐     ┌──────────────────────┐     ┌──────────────────────┐
  │  Raw XML     │     │  Open Food Facts API │     │  Front‑end (Vue/React)│
  │  (ANSES)     │←───│  (urllib.request)     │←───│  (French UI)          │
  └─────┬───────┘     └───────┬───────────────┘     └──────────────┬───────┘
        │                        │                            │
        ▼                        ▼                            ▼
  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
  │ services/ciqual_import.py  │  │ services/off_service.py  │  │ services/ciqual_service.py │
  └─────────────┬────────────┘  └─────────────┬────────────┘  └───────┬─────────────┘
                │                    │                    │
                ▼                    ▼                    ▼
  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
  │  ciqual_entries      │  │  (in‑memory search) │  │  (ilike lookup)     │
  │  (PostgreSQL)        │  └─────────────────────┘  └─────────────────────┘
  └───────┬───────────────┘
          │
          ▼
  ┌─────────────────────┐
  │  FastAPI Endpoints  │
  │  (pre‑parse, analyze, admin/import_ciqual) │
  └─────────────────────┘

  - Raw Ingredients – Official ANSES XML dump (alim_YYYY_MM_DD.xml, compo_YYYY_MM_DD.xml, const_YYYY_MM_DD.xml).
  - Processed Goods – Fetched live via Open Food Facts (urllib).
  - Dual‑energy – kcal and kj are persisted separately; the /recipes/analyze endpoint aggregates the column
    chosen by the caller (energy_unit="kcal" or "kj").
  - Human‑in‑the‑loop – /recipes/pre‑parse returns suggestions; the user can confirm or refine before the final
    calculation.

  ———

  ## 4. Implementation Highlights & Critical Design Decisions

  | Decision | Rationale |
  |----------|-----------|
  | XML parser in services/ciqual_import.py | Uses xml.etree.ElementTree for low‑memory, streaming parsing. |
  | Whitespace & token cleaning | _clean_float maps "-", "<LOQ", "traces" → None. |
  | Dual‑energy storage | kcal and kj columns are filled directly from XML; no conversion multiplier. |
  | Bulk loading | db.bulk_save_objects with a 500‑row chunk; truncates table before import. |
  | Endpoint /recipes/analyze | Accepts query param energy_unit: Literal["kcal","kj"]. Aggregates that column
  and returns energy_total. |
  | Admin import route | POST /admin/import_ciqual accepts three multipart XML files (alim_file, compo_file,
  const_file). |
  | Security | Admin routes currently public; plan to add basic auth or RBAC. |
  | No external HTTP libs | All external API calls use urllib.request per policy. |

  ### 4.1 Database Schema (database.py)

  class CiqualEntry(Base):
      __tablename__ = "ciqual_entries"

      id = Column(Integer, primary_key=True, index=True)
      ciqual_code = Column(String, unique=True, nullable=False)
      name_fr = Column(String, nullable=False)
      name_en = Column(String, nullable=True)
      kcal = Column(Float, nullable=True)
      kj = Column(Float, nullable=True)
      protein = Column(Float, nullable=True)
      carbs = Column(Float, nullable=True)
      fat = Column(Float, nullable=True)
      fiber = Column(Float, nullable=True)

  ### 4.2 services/ciqual_import.py (excerpt)

  def import_ciqual_xml_data(
      alim_xml_content: str,
      compo_xml_content: str,
      const_xml_content: str,
      db: Session,
  ) -> int:
      # 1. Parse const → nutrient map
      # 2. Parse alim → foods dict (name_fr/en, empty macros)
      # 3. Parse compo → inject native kcal / kj / protein / carbs / fat / fiber
      # 4. Bulk insert with 500‑row chunk

  ### 4.3 API Endpoint Logic (main.py)

  @app.post("/recipes/analyze")
  def analyze_recipe(
      recipe: RecipeCreate,
      db: Session = Depends(get_db),
      energy_unit: Literal["kcal", "kj"] = "kcal",
  ):
      totals = {"kcal": 0.0, "kj": 0.0, "protein": 0.0, ...}
      for ing in recipe.ingredients:
          nutrients = _lookup_nutrient(db, ing.name)          # returns both kcal & kj
          scaled = _scale_nutrients(nutrients, ing.quantity_g)
          for key in totals:
              totals[key] += scaled[key]

      servings = recipe.servings
      per_serving = {k: v / servings for k, v in totals.items()}
      energy_total = totals[energy_unit]

      return {
          "total": totals,
          "per_serving": per_serving,
          "energy_unit": energy_unit,
          "energy_total": energy_total,
      }

  ———

  ## 5. Project Structure

  ├── database.py          # PostgreSQL engine, Base, CiqualEntry, init_db()
  ├── models.py            # Pydantic schemas: RecipeCreate, Ingredient, etc.
  ├── main.py              # FastAPI app, endpoints, dependency injection
  ├── services/
  │   ├── ciqual_import.py # XML parser & bulk importer
  │   ├── ciqual_service.py# Local case‑insensitive lookup
  │   └── off_service.py   # Open Food Facts API client via urllib
  ├── data/                # Placeholder for official ANSES XML dumps
  ├── requirements.txt     # Production dependencies
  └── nutriapp.md          # This onboarding guide

  ———

  ## 6. Data Seeding & Administration Route

  ### 6.1 Endpoint

  POST /admin/import_ciqual

  ### 6.2 Request

  multipart/form-data
    - alim_file   (xml)
    - compo_file  (xml)
    - const_file  (xml)

  ### 6.3 Behavior

  1. Truncate ciqual_entries.
  2. Parse the three XML streams with import_ciqual_xml_data.
  3. Bulk‑save all entries (500‑row batches).
  4. Respond with { "rows_imported": 12345 }.

  ———

  ## 7. Roadmap & Next Steps

  | Milestone | Description | Status |
  |-----------|-------------|--------|
  | Migrations | Run init_db() to create the schema. | ✅ |
  | First XML Seeding | Upload the three XML files from database/ciqual_2025-11-03/ via Swagger UI. Verify row
  count. | ✅ |
  | Cooking Yields | Add retention_factor (e.g., 0.85) to model weight loss during cooking. | ☐ |
  | Unit‑Conversion | Map common units (cl, can, unit) to grams in the ingredient schema. | ☐ |
  | Security | Protect /admin/* with basic auth or role‑based access control. | ☐ |
  | Dockerization | Create Dockerfile & docker‑compose.yml. | ☐ |
  | CI/CD | Automated tests, linting, code coverage. | ☐ |

  ———

  ## 8. Developer Quick‑Start

  # 1. Clone
  git clone https://github.com/yourorg/nutri-app.git
  cd nutri-app

  # 2. Virtualenv
  python -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt

  # 3. Environment
  export DATABASE_URL=postgresql://user:pass@localhost:5432/nutri_app

  # 4. Migrations
  python -c "import database; database.init_db()"

  # 5. Run server
  uvicorn main:app --reload

  # 6. Import CIQUAL data (Swagger UI or curl)
  curl -X POST -F "alim_file=@database/ciqual_2025-11-03/alim_2025-11-03.xml" \
       -F "compo_file=@database/ciqual_2025-11-03/compo_2025-11-03.xml" \
       -F "const_file=@database/ciqual_2025-11-03/const_2025-11-03.xml" \
       http://localhost:8000/admin/import_ciqual

  # 7. Test recipe analysis
  curl -X POST -H "Content-Type: application/json" \
       -d '{"ingredients":[{"name":"Pastis","quantity_g":100,"servings":2}],"servings":2}' \
       "http://localhost:8000/recipes/analyze?energy_unit=kj"

  ———

  ## 9. Appendices

  ### 9.1 services/ciqual_import.py (full content)

  """CIQUAL import utilities.

  The primary public function – :func:`import_ciqual_xml_data` – parses the
  official ANSES XML payloads (food list, composition list, and constituent list)
  and bulk‑inserts the resulting nutrition profiles into the
  ``ciqual_entries`` table.

  The module also provides a tiny CSV‑to‑database helper that is kept
  for backward compatibility with legacy imports.
  """

  from __future__ import annotations

  import csv
  from io import StringIO
  from typing import Dict, List, Optional

  from xml.etree import ElementTree as ET

  from sqlalchemy.orm import Session

  from database import CiqualEntry


  def _clean_float(val: Optional[str]) -> Optional[float]:
      """Convert a text representation of a numeric value into ``float``."""
      if val is None:
          return None
      val = val.strip()
      if not val:
          return None
      val_lc = val.replace(",", ".").lower()
      if val_lc in {"-", "<loq", "traces"}:
          return None
      try:
          return float(val_lc)
      except ValueError:
          return None


  def import_ciqual_from_stream(file_content: str, db: Session) -> int:
      """Import CIQUAL data from a CSV string."""
      keyword_map = {
          "ciqual_code": ["code"],
          "name_fr": ["nom", "aliment"],
          "kcal": ["kcal", "energie"],
          "protein": ["protéine", "protein"],
          "carbs": ["glucide", "carbohydrate"],
          "fat": ["lipide", "fat"],
          "fiber": ["fibre"],
      }

      reader = csv.DictReader(StringIO(file_content))
      headers = [h.lower() for h in reader.fieldnames or []]
      column_map: Dict[str, str] = {}
      for std, keywords in keyword_map.items():
          for kw in keywords:
              for h in headers:
                  if kw in h:
                      column_map[std] = h
                      break
              if std in column_map:
                  break

      db.query(CiqualEntry).delete(synchronize_session=False)
      db.commit()

      objs: List[CiqualEntry] = []
      count = 0
      batch_size = 500
      for row in reader:
          obj = CiqualEntry(
              ciqual_code=row.get(column_map.get("ciqual_code", ""), ""),
              name_fr=row.get(column_map.get("name_fr", ""), ""),
              name_en="",
              kcal=_clean_float(row.get(column_map.get("kcal"))),
              protein=_clean_float(row.get(column_map.get("protein"))),
              carbs=_clean_float(row.get(column_map.get("carbs"))),
              fat=_clean_float(row.get(column_map.get("fat"))),
              fiber=_clean_float(row.get(column_map.get("fiber"))),
          )
          objs.append(obj)
          if len(objs) >= batch_size:
              db.bulk_save_objects(objs)
              db.commit()
              count += len(objs)
              objs = []

      if objs:
          db.bulk_save_objects(objs)
          db.commit()
          count += len(objs)

      return count


  def import_ciqual_xml_data(
      alim_xml_content: str,
      compo_xml_content: str,
      const_xml_content: str,
      db: Session,
  ) -> int:
      """Import CIQUAL data from the official ANSES XML payloads."""
      # 1. Constituent mapping – const_code → nutrient name
      const_root = ET.fromstring(const_xml_content)
      const_map: Dict[int, str] = {}
      for const in const_root.iter("CONST"):
          code_text = const.findtext("const_code")
          if not code_text:
              continue
          code = int(code_text.strip())
          name_fr = (const.findtext("const_nom_fr") or "").lower()
          name_eng = (const.findtext("const_nom_eng") or "").lower()
          if "kcal" in name_fr or "kcal" in name_eng:
              const_map[code] = "kcal"
          elif "kJ" in name_fr or "kJ" in name_eng or "kj" in name_fr or "kj" in name_eng:
              const_map[code] = "kj"
          elif "proté" in name_fr or "protein" in name_fr:
              const_map[code] = "protein"
          elif "gluc" in name_fr or "carbohydrate" in name_fr:
              const_map[code] = "carbs"
          elif "lip" in name_fr or "fat" in name_fr:
              const_map[code] = "fat"
          elif "fib" in name_fr or "fiber" in name_fr:
              const_map[code] = "fiber"

      # 2. Food list – alim_code → basic data
      alim_root = ET.fromstring(alim_xml_content)
      foods: Dict[int, Dict[str, Optional[float]]] = {}
      for alim in alim_root.iter("ALIM"):
          code_text = alim.findtext("alim_code")
          if not code_text:
              continue
          code = int(code_text.strip())
          name_fr = (alim.findtext("alim_nom_fr") or "").strip()
          name_en = (alim.findtext("alim_nom_eng") or "").strip()
          foods[code] = {
              "name_fr": name_fr,
              "name_en": name_en,
              "kcal": None,
              "kj": None,
              "protein": None,
              "carbs": None,
              "fat": None,
              "fiber": None,
          }

      # 3. Composition – inject native values
      compo_root = ET.fromstring(compo_xml_content)
      for comp in compo_root.iter("COMPO"):
          alim_code_text = comp.findtext("alim_code")
          const_code_text = comp.findtext("const_code")
          teneur_text = comp.findtext("teneur")
          if not (alim_code_text and const_code_text and teneur_text):
              continue
          try:
              alim_code = int(alim_code_text.strip())
              const_code = int(const_code_text.strip())
              value = _clean_float(teneur_text)
          except ValueError:
              continue
          nutrient = const_map.get(const_code)
          if not nutrient or value is None:
              continue
          food_entry = foods.get(alim_code)
          if food_entry:
              food_entry[nutrient] = value

      # 4. Persist results
      db.query(CiqualEntry).delete(synchronize_session=False)
      db.commit()

      objs: List[CiqualEntry] = []
      count = 0
      batch_size = 500
      for code, data in foods.items():
          obj = CiqualEntry(
              ciqual_code=str(code),
              name_fr=data["name_fr"],
              name_en=data["name_en"],
              kcal=data["kcal"],
              kj=data["kj"],
              protein=data["protein"],
              carbs=data["carbs"],
              fat=data["fat"],
              fiber=data["fiber"],
          )
          objs.append(obj)
          if len(objs) >= batch_size:
              db.bulk_save_objects(objs)
              db.commit()
              count += len(objs)
              objs = []

      if objs:
          db.bulk_save_objects(objs)
          db.commit()
          count += len(objs)

      return count

  ### 9.2 Pydantic Schema (models.py)

  class IngredientCreate(BaseModel):
      name: str
      quantity_g: float

  ### 9.3 API Docs (/docs)

  FastAPI automatically exposes the energy_unit query param:

  energy_unit:
    type: string
    enum: [kcal, kj]
    default: kcal

  ———

  End of Documentation