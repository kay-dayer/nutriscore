"""Pydantic schemas used by the FastAPI endpoints."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class IngredientBase(BaseModel):
    name: str = Field(..., example="Tomates fraîches")
    quantity_g: float = Field(..., example=500.0)


class IngredientCreate(IngredientBase):
    pass


class Ingredient(IngredientCreate):
    id: int
    class Config:
        orm_mode = True


class RecipeBase(BaseModel):
    name: str
    servings: int = Field(..., gt=0)
    ingredients: List[IngredientBase]


class RecipeCreate(RecipeBase):
    pass


class Recipe(RecipeBase):
    id: int
    class Config:
        orm_mode = True

