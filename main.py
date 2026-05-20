"""FastAPI entry point for the Nutri‑app (PostgreSQL backend)."""

from __future__ import annotations

import json
from typing import Dict, List

import uvicorn
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from database import SessionLocal, init_db, CiqualEntry
from models import RecipeCreate, Recipe, IngredientCreate, Ingredient
from sqlalchemy.orm import Session
from services.ciqual_service import search_ciqual_by_keyword
from services.off_service import search_by_keyword as off_search

# ---------------------------------------------------------------------
# Application setup
# ---------------------------------------------------------------------
app = FastAPI(title="Nutri‑app API")


@app.on_event("startup")
def on_startup() -> None:
    init_db()


def get_db() -> Session:
    """SQLAlchemy session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------
# Core endpoints
# ---------------------------------------------------------------------
@app.post("/recipes/", response_model=Recipe)
def create_recipe(recipe: RecipeCreate, db: Session = Depends(get_db)):
    """Store a recipe in memory (no persistence implemented)."""
    return Recipe(**recipe.dict())


# ---------------------------------------------------------------------
# Open Food Facts search
# ---------------------------------------------------------------------
@app.get("/off/search/", response_model=List[Dict])
def off_search_endpoint(
    keyword: str = Query(..., description="French keyword to search for"),
    limit: int = Query(5, description="Maximum number of results"),
):
    """Search Open Food Facts for products matching *keyword*."""
    return off_search(keyword, limit=limit)


# ---------------------------------------------------------------------
# Helper functions for analysis
# ---------------------------------------------------------------------
def _lookup_nutrient(
    db: Session,
    ingredient_name: str,
):
    """Return nutrient dict for *ingredient_name*.

    1. Try CIQUAL lookup (case‑insensitive).
    2. If not found, search OFF and pick first match.
    3. Return a dict with keys: kcal, protein, carbs, fat, fiber.
    """
    ciqual_results = search_ciqual_by_keyword(db, ingredient_name, limit=1)
    if ciqual_results:
        entry = ciqual_results[0]
        return {
            "kcal": entry.kcal,
            "protein": entry.protein,
            "carbs": entry.carbs,
            "fat": entry.fat,
            "fiber": entry.fiber,
        }
    off_results = off_search(ingredient_name, limit=1)
    if off_results:
        return off_results[0]
    raise HTTPException(
        status_code=404,
        detail=f"Ingredient '{ingredient_name}' not found in CIQUAL or OFF",
    )


def _scale_nutrients(nutrients: Dict[str, float | None], qty_g: float) -> Dict[str, float]:
    """Scale per‑100g nutrients by *qty_g*.

    Missing values are treated as 0.
    """
    factor = qty_g / 100.0
    return {
        "kcal": (nutrients.get("kcal") or 0.0) * factor,
        "protein": (nutrients.get("protein") or 0.0) * factor,
        "carbs": (nutrients.get("carbs") or 0.0) * factor,
        "fat": (nutrients.get("fat") or 0.0) * factor,
        "fiber": (nutrients.get("fiber") or 0.0) * factor,
    }


# ---------------------------------------------------------------------
# Recipe analysis endpoint
# ---------------------------------------------------------------------
@app.post("/recipes/analyze")
def analyze_recipe(recipe: RecipeCreate, db: Session = Depends(get_db)):
    """Analyze a recipe and return total & per‑serving macro‑nutrients.

    The result format:
    {
        "total": {"kcal": ..., "protein": ..., "carbs": ..., "fat": ..., "fiber": ...},
        "per_serving": {"kcal": ..., ...}
    }
    """
    totals = {"kcal": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "fiber": 0.0}
    for ing in recipe.ingredients:
        nutrients = _lookup_nutrient(db, ing.name)
        scaled = _scale_nutrients(nutrients, ing.quantity_g)
        for key in totals:
            totals[key] += scaled[key]
    servings = recipe.servings
    per_serving = {k: v / servings for k, v in totals.items()}
    return {"total": totals, "per_serving": per_serving}
def _exact_match_ciqual(ingredient_name: str, results: List[CiqualEntry]) -> bool:
    return any((ci.name_fr or "").lower() == ingredient_name.lower() for ci in results)


def _exact_match_off(ingredient_name: str, results: List[Dict]) -> bool:
    return any((o.get("product_name_fr") or "").lower() == ingredient_name.lower() for o in results)


@app.post("/recipes/pre-parse")
def pre_parse(recipe: RecipeCreate, db: Session = Depends(get_db)):
    """Pre‑parse ingredients and return suggestions.

    The response format:
    {
        "ingredients": [
            {
                "original_name": "...",
                "quantity_g": 123,
                "ciqual_suggestions": [...],
                "off_suggestions": [...],
                "status": "exact_match" | "multiple_choices" | "not_found"
            },
            ...
        ]
    }
    """
    results: List[Dict] = []
    for ing in recipe.ingredients:
        ciqual_results = search_ciqual_by_keyword(db, ing.name, limit=3)
        off_results = off_search(ing.name, limit=3)

        # Determine status
        if _exact_match_ciqual(ing.name, ciqual_results) or _exact_match_off(ing.name, off_results):
            status = "exact_match"
        elif ciqual_results or off_results:
            status = "multiple_choices"
        else:
            status = "not_found"

        results.append(
            {
                "original_name": ing.name,
                "quantity_g": ing.quantity_g,
                "ciqual_suggestions": [
                    {
                        "ciqual_code": ci.ciqual_code,
                        "name_fr": ci.name_fr,
                        "kcal": ci.kcal,
                        "protein": ci.protein,
                        "carbs": ci.carbs,
                        "fat": ci.fat,
                        "fiber": ci.fiber,
                    }
                    for ci in ciqual_results
                ],
                "off_suggestions": [
                    {
                        "product_name_fr": o.get("product_name_fr"),
                        "kcal": o.get("kcal"),
                        "protein": o.get("protein"),
                        "carbs": o.get("carbs"),
                        "fat": o.get("fat"),
                        "fiber": o.get("fiber"),
                    }
                    for o in off_results
                ],
                "status": status,
            }
        )
    return {"ingredients": results}


# ---------------------------------------------------------------------
# Run with: uvicorn main:app --reload
# ---------------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
