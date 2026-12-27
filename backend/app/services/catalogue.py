"""Catalogue queries over the checked-in synthetic dataset with O(1) indexes."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATASET = Path(__file__).resolve().parents[3] / "dataset"


def _read(name: str) -> list[dict[str, Any]]:
    return json.loads((DATASET / name).read_text(encoding="utf-8"))


RESTAURANTS: list[dict[str, Any]] = _read("restaurants.json")
DISHES: list[dict[str, Any]] = _read("dishes.json")

# Precomputed O(1) lookup and filter indexes (invalidated by rebuild_indexes()).
RESTAURANT_BY_ID: dict[str, dict[str, Any]] = {}
DISH_BY_ID: dict[str, dict[str, Any]] = {}
DISHES_BY_RESTAURANT: dict[str, list[dict[str, Any]]] = {}
_RESTAURANT_SEARCH_INDEX: list[tuple[dict[str, Any], str, str, str, int]] = []
_DISH_SEARCH_INDEX: list[tuple[dict[str, Any], str]] = []


def rebuild_indexes() -> None:
    """Rebuild in-memory lookup indexes from current RESTAURANTS and DISHES."""
    global RESTAURANT_BY_ID, DISH_BY_ID, DISHES_BY_RESTAURANT
    global _RESTAURANT_SEARCH_INDEX, _DISH_SEARCH_INDEX

    RESTAURANT_BY_ID = {r["id"]: r for r in RESTAURANTS}
    DISH_BY_ID = {d["id"]: d for d in DISHES}

    by_restaurant: dict[str, list[dict[str, Any]]] = {}
    dish_search: list[tuple[dict[str, Any], str]] = []
    for d in DISHES:
        by_restaurant.setdefault(d["restaurant_id"], []).append(d)
        dish_search.append((d, d["name"].casefold()))
    DISHES_BY_RESTAURANT = by_restaurant
    _DISH_SEARCH_INDEX = dish_search

    _RESTAURANT_MIN_DISH_PRICE: dict[str, float] = {
        rid: min(float(d["price"]) for d in items)
        for rid, items in by_restaurant.items()
        if items
    }
    _RESTAURANT_MIN_SPICE: dict[str, int] = {
        rid: min(int(d["spice_level"]) for d in items if d.get("spice_level") is not None)
        for rid, items in by_restaurant.items()
        if any(d.get("spice_level") is not None for d in items)
    }
    _RESTAURANT_MIN_PREP: dict[str, int] = {
        rid: min(int(d["prep_minutes"]) for d in items if d.get("prep_minutes") is not None)
        for rid, items in by_restaurant.items()
        if any(d.get("prep_minutes") is not None for d in items)
    }
    _RESTAURANT_DIETS: dict[str, frozenset[str]] = {
        rid: frozenset(str(d.get("veg_type", "")).strip().lower() for d in items if d.get("veg_type"))
        for rid, items in by_restaurant.items()
    }
    _RESTAURANT_HAS_JAIN: dict[str, bool] = {
        rid: any(
            str(d.get("veg_type", "")).strip().lower() == "veg" and bool(d.get("jain_friendly"))
            for d in items
        )
        for rid, items in by_restaurant.items()
    }

    _RESTAURANT_SEARCH_INDEX = [
        (
            r,
            f"{r['name']} {r['description']}".casefold(),
            r["city"].casefold(),
            r["cuisine"].casefold(),
            r["price_band"],
            _RESTAURANT_MIN_DISH_PRICE.get(r["id"]),
            _RESTAURANT_MIN_SPICE.get(r["id"]),
            float(r["rating"]) if r.get("rating") is not None else None,
            _RESTAURANT_MIN_PREP.get(r["id"]),
            _RESTAURANT_DIETS.get(r["id"], frozenset()),
            _RESTAURANT_HAS_JAIN.get(r["id"], False),
        )
        for r in RESTAURANTS
    ]


rebuild_indexes()


def search_restaurants(
    *,
    q: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    price_band: int | None = None,
    max_budget: float | None = None,
    max_spice: int | None = None,
    min_rating: float | None = None,
    diet: str | None = None,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
    max_eta_minutes: int | None = None,
    offset: int = 0,
    limit: int = 20,
) -> list[dict[str, Any]]:
    from app.services.eta import compute_delivery_eta

    needle = q.casefold() if q else None
    city_cf = city.casefold() if city else None
    cuisine_cf = cuisine.casefold() if cuisine else None
    diet_cf = diet.strip().lower() if diet else None
    has_coords = delivery_lat is not None and delivery_lng is not None

    if (
        not needle
        and not city_cf
        and not cuisine_cf
        and price_band is None
        and max_budget is None
        and max_spice is None
        and min_rating is None
        and not diet_cf
        and not (has_coords and max_eta_minutes is not None)
    ):
        return RESTAURANTS[offset:offset + limit]

    results: list[dict[str, Any]] = []
    end = offset + limit
    matched = 0
    for (
        row,
        text_cf,
        row_city_cf,
        row_cuisine_cf,
        row_band,
        min_dish_price,
        min_spice,
        row_rating,
        min_prep,
        row_diets,
        has_jain,
    ) in _RESTAURANT_SEARCH_INDEX:
        if city_cf and row_city_cf != city_cf:
            continue
        if price_band is not None and row_band != price_band:
            continue
        if max_budget is not None:
            if min_dish_price is None or min_dish_price > max_budget:
                continue
        if max_spice is not None:
            if min_spice is None or min_spice > max_spice:
                continue
        if min_rating is not None:
            if row_rating is None or row_rating < min_rating:
                continue
        if diet_cf:
            if diet_cf == "nonveg" and "nonveg" not in row_diets:
                continue
            elif diet_cf == "veg" and "veg" not in row_diets:
                continue
            elif diet_cf in ("eggetarian", "egg") and not (row_diets & {"veg", "egg"}):
                continue
            elif diet_cf == "jain" and not has_jain:
                continue
        if has_coords and max_eta_minutes is not None:
            eta = compute_delivery_eta(
                restaurant_lat=row.get("lat"),
                restaurant_lng=row.get("lng"),
                delivery_lat=delivery_lat,
                delivery_lng=delivery_lng,
                prep_minutes=min_prep,
            )
            if eta is None or eta.total_eta_minutes > max_eta_minutes:
                continue
        if cuisine_cf and cuisine_cf not in row_cuisine_cf:
            continue
        if needle and needle not in text_cf:
            continue
        if matched >= offset:
            results.append(row)
            if len(results) >= limit or matched + 1 >= end:
                break
        matched += 1
    return results


def get_restaurant(restaurant_id: str) -> dict[str, Any] | None:
    return RESTAURANT_BY_ID.get(restaurant_id)


def search_dishes(
    *,
    q: str | None = None,
    restaurant_id: str | None = None,
    veg_type: str | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    offset: int = 0,
    limit: int = 20,
) -> list[dict[str, Any]]:
    needle = q.casefold() if q else None

    # Fast path for restaurant menu browsing: O(menu_size) instead of O(3000).
    if restaurant_id is not None:
        source = DISHES_BY_RESTAURANT.get(restaurant_id)
        if not source:
            return []
        if (
            not needle
            and not veg_type
            and min_spice is None
            and max_spice is None
            and min_price is None
            and max_price is None
        ):
            return source[offset:offset + limit]
        iterable = ((d, d["name"].casefold()) for d in source)
    else:
        if (
            not needle
            and not veg_type
            and min_spice is None
            and max_spice is None
            and min_price is None
            and max_price is None
        ):
            return DISHES[offset:offset + limit]
        iterable = iter(_DISH_SEARCH_INDEX)

    results: list[dict[str, Any]] = []
    matched = 0
    for d, name_cf in iterable:
        if veg_type and d["veg_type"] != veg_type:
            continue
        if min_spice is not None and d["spice_level"] < min_spice:
            continue
        if max_spice is not None and d["spice_level"] > max_spice:
            continue
        if min_price is not None and d["price"] < min_price:
            continue
        if max_price is not None and d["price"] > max_price:
            continue
        if needle and needle not in name_cf:
            continue
        if matched >= offset:
            results.append(d)
            if len(results) >= limit:
                break
        matched += 1
    return results


def get_dish(dish_id: str) -> dict[str, Any] | None:
    return DISH_BY_ID.get(dish_id)
