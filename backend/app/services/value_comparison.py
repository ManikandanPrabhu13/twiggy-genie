"""Explainable Best-Value Comparison service for Twiggy Genie.

Compares actual available catalogue dishes using transparent, stated criteria:
- dish price (₹)
- restaurant rating (only when present)
- preparation time & Haversine delivery ETA (only when coordinates exist)
- hard dietary and allergen compatibility via ``enforce_dish_safety()``

Never invents missing ratings, ETAs, ingredients, or prices, and never uses an
opaque black-box score.
"""

from __future__ import annotations

from typing import Any

from app.policies import PolicyViolation, enforce_dish_safety
from app.services import catalogue
from app.services.eta import compute_delivery_eta


def _is_safe(dish: dict[str, Any], user_diet: str | None, user_allergens: list[str] | None) -> bool:
    try:
        enforce_dish_safety(dish, user_diet=user_diet, user_allergens=user_allergens)
        return True
    except PolicyViolation:
        return False


def compare_best_value_dishes(
    *,
    query: str,
    city: str | None = None,
    max_budget: float | None = None,
    user_diet: str | None = None,
    user_allergens: list[str] | None = None,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Return actual matching dishes with transparent cheapest, fastest, highest-rated, and best-value picks."""
    needle = (query or "").strip().casefold()
    city_cf = city.strip().casefold() if city else None
    has_coords = delivery_lat is not None and delivery_lng is not None

    candidates: list[dict[str, Any]] = []
    for dish in catalogue.search_dishes(q=needle or None, limit=500):
        if not dish.get("available", True):
            continue
        if max_budget is not None and float(dish["price"]) > max_budget:
            continue
        if not _is_safe(dish, user_diet, user_allergens):
            continue
        rest = catalogue.get_restaurant(dish["restaurant_id"])
        if rest is None or rest.get("is_open") is False:
            continue
        if city_cf and str(rest.get("city", "")).casefold() != city_cf:
            continue

        eta = None
        if has_coords:
            eta_obj = compute_delivery_eta(
                restaurant_lat=rest.get("lat"),
                restaurant_lng=rest.get("lng"),
                delivery_lat=delivery_lat,
                delivery_lng=delivery_lng,
                prep_minutes=dish.get("prep_minutes"),
            )
            eta = eta_obj.to_dict() if eta_obj is not None else None

        rating = float(rest["rating"]) if rest.get("rating") is not None else None
        price = float(dish["price"])
        prep = int(dish["prep_minutes"]) if dish.get("prep_minutes") is not None else None
        value_ratio = round(rating / price, 4) if (rating is not None and price > 0) else None

        candidates.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": rest["id"],
            "restaurant_name": rest["name"],
            "city": rest["city"],
            "price": price,
            "rating": rating,
            "prep_minutes": prep,
            "eta": eta,
            "veg_type": dish.get("veg_type"),
            "rating_per_rupee": value_ratio,
        })

    if not candidates:
        return {
            "query": query,
            "count": 0,
            "candidates": [],
            "picks": {},
            "explanation": "No available matching dishes satisfied the dietary, allergen, city, and budget constraints.",
            "eta_available": False,
        }

    cheapest = min(candidates, key=lambda c: c["price"])
    rated = [c for c in candidates if c["rating"] is not None]
    highest_rated = max(rated, key=lambda c: c["rating"]) if rated else None
    with_eta = [c for c in candidates if c["eta"] is not None]
    fastest = min(with_eta, key=lambda c: c["eta"]["total_eta_minutes"]) if with_eta else None
    with_ratio = [c for c in candidates if c["rating_per_rupee"] is not None]
    best_value = max(with_ratio, key=lambda c: c["rating_per_rupee"]) if with_ratio else cheapest

    return {
        "query": query,
        "count": min(len(candidates), limit),
        "candidates": candidates[:limit],
        "picks": {
            "cheapest": cheapest,
            "highest_rated": highest_rated,
            "fastest": fastest,
            "best_value": best_value,
        },
        "eta_available": bool(with_eta),
        "scoring_formula": "best_value = restaurant_rating / dish_price (transparent ratio; higher is better)",
        "warning": "Allergen and ingredient information is incomplete; not certified safe.",
    }
