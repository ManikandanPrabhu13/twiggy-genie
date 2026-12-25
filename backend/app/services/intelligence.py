"""Deterministic catalogue intelligence with precomputed token & safety indexes."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from app.services import catalogue

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(name: str) -> frozenset[str]:
    return frozenset(token for token in _TOKEN_RE.findall(name.casefold()) if len(token) > 2)


# Precomputed metadata per dish for fast compare_dish() and recommend().
# tuple: (dish, restaurant, name_tokens, cuisine_cf, city_cf, allergen_frozenset, value_score)
_DISH_META: list[tuple[dict[str, Any], dict[str, Any], frozenset[str], str, str, frozenset[str], float]] = []
_DISH_META_BY_ID: dict[str, tuple[dict[str, Any], dict[str, Any], frozenset[str], str, str, frozenset[str], float]] = {}


def rebuild_intelligence_indexes() -> None:
    """Rebuild precomputed intelligence indexes and clear cached comparisons."""
    global _DISH_META, _DISH_META_BY_ID
    meta: list[tuple[dict[str, Any], dict[str, Any], frozenset[str], str, str, frozenset[str], float]] = []
    by_id: dict[str, tuple[dict[str, Any], dict[str, Any], frozenset[str], str, str, frozenset[str], float]] = {}
    for dish in catalogue.DISHES:
        restaurant = catalogue.RESTAURANT_BY_ID.get(dish["restaurant_id"])
        if restaurant is None:
            continue
        entry = (
            dish,
            restaurant,
            _tokens(dish["name"]),
            restaurant["cuisine"].casefold(),
            restaurant["city"].casefold(),
            frozenset(str(a).casefold() for a in dish.get("allergens", [])),
            round(float(dish["rating"]) / max(float(dish["price"]), 1) * 100, 4),
        )
        meta.append(entry)
        by_id[dish["id"]] = entry
    _DISH_META = meta
    _DISH_META_BY_ID = by_id
    _compare_dish_cached.cache_clear()


def rank_restaurants(
    *,
    city: str | None = None,
    cuisine: str | None = None,
    price_band: int | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    rows = catalogue.search_restaurants(
        city=city, cuisine=cuisine, price_band=price_band, limit=100
    )
    rows = sorted(rows, key=lambda r: (-float(r["rating"]), r["price_band"], r["id"]))[:limit]
    return [
        {
            "item": r,
            "score": round(float(r["rating"]), 3),
            "explanation": [
                f"Catalogue rating: {r['rating']}/5",
                f"Price band: {r['price_band']}",
            ],
        }
        for r in rows
    ]


def top_dishes(
    restaurant_id: str,
    *,
    limit: int = 10,
    veg_type: str | None = None,
    cuisine: str | None = None,
    max_spice: int | None = None,
) -> list[dict[str, Any]]:
    restaurant = catalogue.get_restaurant(restaurant_id)
    if restaurant is None:
        return []
    if cuisine and cuisine.casefold() not in restaurant["cuisine"].casefold():
        return []
    rows = catalogue.search_dishes(
        restaurant_id=restaurant_id,
        veg_type=veg_type,
        max_spice=max_spice,
        limit=3000,
    )
    rows = sorted(rows, key=lambda d: (-float(d["rating"]), float(d["price"]), d["id"]))[:limit]
    return [
        {
            "item": d,
            "score": round(float(d["rating"]), 3),
            "explanation": [f"Catalogue satisfaction rating: {d['rating']}/5"],
        }
        for d in rows
    ]


@lru_cache(maxsize=256)
def _compare_dish_cached(dish_id: str, limit: int) -> dict[str, Any] | None:
    target_meta = _DISH_META_BY_ID.get(dish_id)
    if target_meta is None:
        return None
    target, _, target_tokens, target_cuisine_cf, _, _, _ = target_meta
    target_veg = target["veg_type"]

    scored: list[tuple[float, str, dict[str, Any]]] = []
    for dish, restaurant, other_tokens, cuisine_cf, _, _, value_score in _DISH_META:
        if dish["id"] == dish_id:
            continue
        inter_size = len(target_tokens & other_tokens)
        same_cuisine = cuisine_cf == target_cuisine_cf
        if inter_size == 0 and not same_cuisine:
            continue
        union_size = len(target_tokens) + len(other_tokens) - inter_size
        overlap = inter_size / max(1, union_size)
        same_diet = dish["veg_type"] == target_veg
        confidence = min(0.95, 0.58 * overlap + 0.22 * same_cuisine + 0.20 * same_diet)
        level = "probable" if confidence >= 0.72 else "weak_candidate"
        details = [
            f"Name token overlap: {overlap:.2f}",
            "Cuisine matches" if same_cuisine else "Cuisine differs",
            "Diet classification matches" if same_diet else "Diet classification differs",
        ]
        cand = {
            "dish": dish,
            "restaurant": restaurant,
            "confidence": round(confidence, 3),
            "equivalence": level,
            "explanation": details,
            "value_score": value_score,
            "value_formula": "catalogue rating / listed price × 100; not a popularity or revenue metric",
            "comparison": {
                "price": {"query": target["price"], "candidate": dish["price"]},
                "rating": {"query": target["rating"], "candidate": dish["rating"]},
                "spice_level": {"query": target["spice_level"], "candidate": dish["spice_level"]},
                "veg_type": {"query": target_veg, "candidate": dish["veg_type"]},
            },
        }
        scored.append((-round(confidence, 3), dish["id"], cand))

    scored.sort(key=lambda item: (item[0], item[1]))
    return {
        "query_dish": target,
        "candidates": [item[2] for item in scored[:limit]],
        "unavailable_metrics": [
            "popularity",
            "revenue",
            "trending",
            "rating_sample_size",
            "verified_equivalence",
        ],
        "source": "synthetic_dataset",
    }


def compare_dish(dish_id: str, *, limit: int = 10) -> dict[str, Any] | None:
    return _compare_dish_cached(dish_id, limit)


def recommend(request: Any) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    excluded = 0
    allergens = frozenset(x.casefold() for x in request.allergens)
    cuisines = tuple(x.casefold() for x in request.cuisines)
    city_cf = request.city.casefold() if request.city else None
    veg_type = request.veg_type
    min_budget = request.min_budget
    max_budget = request.max_budget
    max_spice = request.max_spice
    jain_friendly = request.jain_friendly

    warnings = [
        "Allergen records are incomplete; absence from a dish record is unknown, not safe.",
        "Ingredient lists are unavailable; avoided-ingredient exclusions cannot be verified.",
        "Dietary certifications beyond catalogue fields are unavailable.",
    ]

    for dish, restaurant, _, cuisine_cf, rest_city_cf, known_allergens, _ in _DISH_META:
        if veg_type and dish["veg_type"] != veg_type:
            excluded += 1
            continue
        if city_cf and rest_city_cf != city_cf:
            excluded += 1
            continue
        price = float(dish["price"])
        if max_budget is not None and price > max_budget:
            excluded += 1
            continue
        if min_budget is not None and price < min_budget:
            excluded += 1
            continue
        if max_spice is not None and dish["spice_level"] > max_spice:
            excluded += 1
            continue
        if jain_friendly and not dish["jain_friendly"]:
            excluded += 1
            continue
        if allergens and (allergens & known_allergens):
            excluded += 1
            continue

        preference_matches: list[str] = []
        cuisine_match = bool(cuisines) and any(pref in cuisine_cf for pref in cuisines)
        if cuisine_match:
            preference_matches.append("cuisine preference")
        if veg_type:
            preference_matches.append("diet classification")
        if jain_friendly:
            preference_matches.append("Jain-friendly flag")
        if max_spice is not None:
            preference_matches.append("spice tolerance")
        if min_budget is not None or max_budget is not None:
            preference_matches.append("budget range")

        rating = float(dish["rating"])
        score = (
            rating / 5 * 0.65
            + (0.2 if cuisine_match else 0)
            + (0.15 if city_cf else 0)
        )
        results.append(
            {
                "item": {"dish": dish, "restaurant": restaurant},
                "score": round(score, 4),
                "explanation": [
                    f"Catalogue rating {rating}/5",
                    *[f"Matches {m}" for m in preference_matches],
                ],
                "preference_matches": preference_matches,
                "allergen_status": (
                    "unknown_or_incomplete"
                    if not known_allergens
                    else "listed_allergens_checked"
                ),
            }
        )

    results.sort(key=lambda x: (-x["score"], x["item"]["dish"]["id"]))
    if allergens:
        warnings.append(
            "Dishes with listed matching allergens were excluded; remaining dishes are not certified safe."
        )
    if request.dietary_restrictions:
        warnings.append("Dietary restrictions cannot be verified from available catalogue fields.")
    if request.avoided_ingredients:
        warnings.append(
            "Avoided ingredients cannot be checked because ingredient lists are unavailable."
        )
    return {
        "recommendations": results[:request.limit],
        "excluded_count": excluded,
        "warnings": warnings,
        "source": "synthetic_dataset",
    }


rebuild_intelligence_indexes()
