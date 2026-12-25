"""Catalogue queries over the checked-in synthetic dataset."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATASET = Path(__file__).resolve().parents[3] / "dataset"


def _read(name: str) -> list[dict[str, Any]]:
    return json.loads((DATASET / name).read_text(encoding="utf-8"))


RESTAURANTS = _read("restaurants.json")
DISHES = _read("dishes.json")


def search_restaurants(*, q: str | None = None, city: str | None = None,
                       cuisine: str | None = None, price_band: int | None = None,
                       offset: int = 0, limit: int = 20) -> list[dict[str, Any]]:
    rows = RESTAURANTS
    if q:
        needle = q.casefold()
        rows = [r for r in rows if needle in r["name"].casefold() or needle in r["description"].casefold()]
    if city:
        rows = [r for r in rows if r["city"].casefold() == city.casefold()]
    if cuisine:
        rows = [r for r in rows if cuisine.casefold() in r["cuisine"].casefold()]
    if price_band is not None:
        rows = [r for r in rows if r["price_band"] == price_band]
    return rows[offset:offset + limit]


def get_restaurant(restaurant_id: str) -> dict[str, Any] | None:
    return next((r for r in RESTAURANTS if r["id"] == restaurant_id), None)


def search_dishes(*, q: str | None = None, restaurant_id: str | None = None,
                  veg_type: str | None = None, min_spice: int | None = None,
                  max_spice: int | None = None, min_price: float | None = None,
                  max_price: float | None = None, offset: int = 0,
                  limit: int = 20) -> list[dict[str, Any]]:
    rows = DISHES
    if q:
        needle = q.casefold()
        rows = [d for d in rows if needle in d["name"].casefold()]
    if restaurant_id:
        rows = [d for d in rows if d["restaurant_id"] == restaurant_id]
    if veg_type:
        rows = [d for d in rows if d["veg_type"] == veg_type]
    if min_spice is not None:
        rows = [d for d in rows if d["spice_level"] >= min_spice]
    if max_spice is not None:
        rows = [d for d in rows if d["spice_level"] <= max_spice]
    if min_price is not None:
        rows = [d for d in rows if d["price"] >= min_price]
    if max_price is not None:
        rows = [d for d in rows if d["price"] <= max_price]
    return rows[offset:offset + limit]


def get_dish(dish_id: str) -> dict[str, Any] | None:
    return next((d for d in DISHES if d["id"] == dish_id), None)
