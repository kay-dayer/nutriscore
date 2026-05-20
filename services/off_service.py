"""Service functions for interacting with Open Food Facts.

Only the `search_by_keyword` function is exposed to the rest of the
application. It performs a French‑language search and returns a list of
normalized product dictionaries suitable for UI consumption.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Dict, List, Optional

BASE_URL = "https://world.openfoodfacts.org"


def _normalize_product(product: Dict) -> Dict:
    """Extract nutritional values from the raw OFF JSON response.

    Keys returned are:
    ``product_name_fr``, ``kcal``, ``protein``, ``carbs``, ``fat`` and
    ``fiber``. Missing values are represented as ``None``.
    """
    nutriments = product.get("nutriments", {})
    return {
        "product_name_fr": product.get("product_name_fr") or product.get("product_name") or "",
        "kcal": nutriments.get("energy-kcal_100g") or nutriments.get("energy-kcal"),
        "protein": nutriments.get("proteins_100g") or nutriments.get("proteins"),
        "carbs": nutriments.get("carbohydrates_100g") or nutriments.get("carbohydrates"),
        "fat": nutriments.get("fat_100g") or nutriments.get("fat"),
        "fiber": nutriments.get("fiber_100g") or nutriments.get("fiber"),
    }


def fetch_by_barcode(barcode: str) -> Optional[Dict]:
    """Retrieve a single product by barcode.

    Returns ``None`` if the product is not found.
    """
    url = f"{BASE_URL}/api/v0/product/{barcode}.json"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    product = data.get("product")
    if not product:
        return None
    return _normalize_product(product)


def search_by_keyword(keyword: str, limit: int = 5) -> List[Dict]:
    """Search Open Food Facts for products matching *keyword*.

    The search is performed in French. Up to ``limit`` results are returned
    as a list of normalized product dictionaries.
    """
    params = {
        "search_terms": keyword,
        "search_simple": 1,
        "fields": (
            "product_name_fr,energy-kcal_100g,proteins_100g,"
            "carbohydrates_100g,fat_100g,fiber_100g"
        ),
        "page_size": limit,
        "sort_by": "unique_scans_n",
        "order": "desc",
        "language": "fr",
        "json": 1,
    }
    try:
        query = urllib.parse.urlencode(params)
        with urllib.request.urlopen(f"{BASE_URL}/cgi/search.pl?{query}", timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []
    products = data.get("products", [])
    if not products:
        return []
    return [_normalize_product(p) for p in products[:limit]]
