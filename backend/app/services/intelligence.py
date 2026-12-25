"""Deterministic catalogue intelligence; no order or trend data is inferred."""
from __future__ import annotations

import re
from typing import Any

from app.services import catalogue


def rank_restaurants(*, city: str | None = None, cuisine: str | None = None,
                     price_band: int | None = None, limit: int = 20) -> list[dict[str, Any]]:
    rows = catalogue.search_restaurants(city=city, cuisine=cuisine, price_band=price_band, limit=100)
    rows = sorted(rows, key=lambda r: (-float(r["rating"]), r["price_band"], r["id"]))[:limit]
    return [{"item": r, "score": round(float(r["rating"]), 3),
             "explanation": [f"Catalogue rating: {r['rating']}/5", f"Price band: {r['price_band']}"]} for r in rows]


def top_dishes(restaurant_id: str, *, limit: int = 10, veg_type: str | None = None,
               cuisine: str | None = None, max_spice: int | None = None) -> list[dict[str, Any]]:
    restaurant = catalogue.get_restaurant(restaurant_id)
    if restaurant is None:
        return []
    if cuisine and cuisine.casefold() not in restaurant["cuisine"].casefold():
        return []
    rows = catalogue.search_dishes(restaurant_id=restaurant_id, veg_type=veg_type,
                                   max_spice=max_spice, limit=3000)
    rows = sorted(rows, key=lambda d: (-float(d["rating"]), float(d["price"]), d["id"]))[:limit]
    return [{"item": d, "score": round(float(d["rating"]), 3),
             "explanation": [f"Catalogue satisfaction rating: {d['rating']}/5"]} for d in rows]


def _tokens(name: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", name.casefold()) if len(token) > 2}


def compare_dish(dish_id: str, *, limit: int = 10) -> dict[str, Any] | None:
    target = catalogue.get_dish(dish_id)
    if target is None:
        return None
    source_restaurant = catalogue.get_restaurant(target["restaurant_id"])
    if source_restaurant is None:
        return None
    target_tokens = _tokens(target["name"])
    candidates = []
    for dish in catalogue.DISHES:
        if dish["id"] == dish_id:
            continue
        restaurant = catalogue.get_restaurant(dish["restaurant_id"])
        if restaurant is None:
            continue
        other_tokens = _tokens(dish["name"])
        overlap = len(target_tokens & other_tokens) / max(1, len(target_tokens | other_tokens))
        same_cuisine = restaurant["cuisine"].casefold() == source_restaurant["cuisine"].casefold()
        same_diet = dish["veg_type"] == target["veg_type"]
        confidence = min(0.95, 0.58 * overlap + 0.22 * same_cuisine + 0.20 * same_diet)
        if overlap == 0 and not same_cuisine:
            continue
        level = "probable" if confidence >= 0.72 else "weak_candidate"
        details = [f"Name token overlap: {overlap:.2f}",
                   "Cuisine matches" if same_cuisine else "Cuisine differs",
                   "Diet classification matches" if same_diet else "Diet classification differs"]
        candidates.append({"dish": dish, "restaurant": restaurant, "confidence": round(confidence, 3),
                           "equivalence": level, "explanation": details,
                           "value_score": round(float(dish["rating"]) / max(float(dish["price"]), 1) * 100, 4),
                           "value_formula": "catalogue rating / listed price × 100; not a popularity or revenue metric",
                           "comparison": {"price": {"query": target["price"], "candidate": dish["price"]},
                                          "rating": {"query": target["rating"], "candidate": dish["rating"]},
                                          "spice_level": {"query": target["spice_level"], "candidate": dish["spice_level"]},
                                          "veg_type": {"query": target["veg_type"], "candidate": dish["veg_type"]}}})
    candidates.sort(key=lambda c: (-c["confidence"], c["dish"]["id"]))
    return {"query_dish": target, "candidates": candidates[:limit],
            "unavailable_metrics": ["popularity", "revenue", "trending", "rating_sample_size", "verified_equivalence"],
            "source": "synthetic_dataset"}


def recommend(request: Any) -> dict[str, Any]:
    restaurants = {r["id"]: r for r in catalogue.RESTAURANTS}
    rows = catalogue.DISHES
    results = []
    excluded = 0
    allergens = {x.casefold() for x in request.allergens}
    cuisines = [x.casefold() for x in request.cuisines]
    warnings = ["Allergen records are incomplete; absence from a dish record is unknown, not safe.",
                "Ingredient lists are unavailable; avoided-ingredient exclusions cannot be verified.",
                "Dietary certifications beyond catalogue fields are unavailable."]
    for dish in rows:
        restaurant = restaurants[dish["restaurant_id"]]
        if request.veg_type and dish["veg_type"] != request.veg_type: excluded += 1; continue
        if request.city and restaurant["city"].casefold() != request.city.casefold(): excluded += 1; continue
        if request.max_budget is not None and float(dish["price"]) > request.max_budget: excluded += 1; continue
        if request.min_budget is not None and float(dish["price"]) < request.min_budget: excluded += 1; continue
        if request.max_spice is not None and dish["spice_level"] > request.max_spice: excluded += 1; continue
        if request.jain_friendly and not dish["jain_friendly"]: excluded += 1; continue
        known = {str(a).casefold() for a in dish.get("allergens", [])}
        if allergens & known: excluded += 1; continue
        preference_matches = []
        cuisine = restaurant["cuisine"].casefold()
        cuisine_match = any(pref in cuisine for pref in cuisines)
        if cuisine_match: preference_matches.append("cuisine preference")
        if request.veg_type: preference_matches.append("diet classification")
        if request.jain_friendly: preference_matches.append("Jain-friendly flag")
        if request.max_spice is not None: preference_matches.append("spice tolerance")
        if request.min_budget is not None or request.max_budget is not None: preference_matches.append("budget range")
        rating = float(dish["rating"])
        score = rating / 5 * 0.65 + (0.2 if cuisine_match else 0) + (0.15 if request.city and restaurant["city"].casefold() == request.city.casefold() else 0)
        results.append({"item": {"dish": dish, "restaurant": restaurant}, "score": round(score, 4),
                        "explanation": [f"Catalogue rating {rating}/5", *[f"Matches {m}" for m in preference_matches]],
                        "preference_matches": preference_matches,
                        "allergen_status": "unknown_or_incomplete" if not dish.get("allergens") else "listed_allergens_checked"})
    results.sort(key=lambda x: (-x["score"], x["item"]["dish"]["id"]))
    if allergens: warnings.append("Dishes with listed matching allergens were excluded; remaining dishes are not certified safe.")
    if request.dietary_restrictions: warnings.append("Dietary restrictions cannot be verified from available catalogue fields.")
    if request.avoided_ingredients: warnings.append("Avoided ingredients cannot be checked because ingredient lists are unavailable.")
    return {"recommendations": results[:request.limit], "excluded_count": excluded,
            "warnings": warnings, "source": "synthetic_dataset"}
