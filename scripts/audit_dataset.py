"""Validate dataset IDs, relationships, value ranges, and CSV/JSON parity."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parents[1] / "dataset"


def _load_json(path: Path) -> list[dict[str, Any]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{path.name} must contain a JSON array of objects")
    return value


def _load_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _normalize_csv(value: str, reference: Any) -> Any:
    if isinstance(reference, bool):
        return value.strip().lower() == "true"
    if isinstance(reference, int) and not isinstance(reference, bool):
        return int(value)
    if isinstance(reference, float):
        return float(value)
    if isinstance(reference, list):
        return [item.strip() for item in value.split(";") if item.strip()]
    return value


def _compare_formats(
    data_dir: Path, name: str, json_rows: list[dict[str, Any]], errors: list[str]
) -> None:
    csv_rows = _load_csv(data_dir / f"{name}.csv")
    if len(csv_rows) != len(json_rows):
        errors.append(f"{name}: CSV/JSON row counts differ")
        return
    json_by_id = {row.get("id"): row for row in json_rows}
    csv_by_id = {row.get("id"): row for row in csv_rows}
    if json_by_id.keys() != csv_by_id.keys():
        errors.append(f"{name}: CSV/JSON IDs differ")
        return
    for record_id, json_row in json_by_id.items():
        csv_row = csv_by_id[record_id]
        if json_row.keys() != csv_row.keys():
            errors.append(f"{name} {record_id}: CSV/JSON fields differ")
            continue
        for key, expected in json_row.items():
            try:
                actual = _normalize_csv(csv_row[key], expected)
            except (TypeError, ValueError):
                errors.append(f"{name} {record_id}: invalid CSV value for {key}")
                continue
            if actual != expected:
                errors.append(f"{name} {record_id}: CSV/JSON value differs for {key}")


def audit_dataset(data_dir: Path = DATA) -> list[str]:
    """Return all validation errors without changing source data."""
    errors: list[str] = []
    try:
        restaurants = _load_json(data_dir / "restaurants.json")
        dishes = _load_json(data_dir / "dishes.json")
        intents = _load_json(data_dir / "intents.json")
        _compare_formats(data_dir, "restaurants", restaurants, errors)
        _compare_formats(data_dir, "dishes", dishes, errors)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return [str(exc)]

    restaurant_ids = [row.get("id") for row in restaurants]
    dish_ids = [row.get("id") for row in dishes]
    if len(restaurant_ids) != len(set(restaurant_ids)):
        errors.append("restaurants: duplicate IDs")
    if len(dish_ids) != len(set(dish_ids)):
        errors.append("dishes: duplicate IDs")
    if restaurant_ids != [f"R{i:03d}" for i in range(1, 121)]:
        errors.append("restaurants: expected preserved IDs R001-R120 in order")
    if dish_ids != [f"D{i:04d}" for i in range(1, 3001)]:
        errors.append("dishes: expected preserved IDs D0001-D3000 in order")
    if len(restaurants) != 120 or len(dishes) != 3000 or len(intents) != 40:
        errors.append("record counts differ from the documented 120/3000/40")
    if len({row.get("city") for row in restaurants}) != 6:
        errors.append("restaurants: expected six cities")

    valid_restaurant_ids = set(restaurant_ids)
    counts: dict[str, int] = {}
    for dish in dishes:
        restaurant_id = dish.get("restaurant_id")
        if restaurant_id not in valid_restaurant_ids:
            errors.append(f"dish {dish.get('id')}: unknown restaurant reference")
        counts[restaurant_id] = counts.get(restaurant_id, 0) + 1
        if dish.get("spice_level") not in range(0, 6):
            errors.append(f"dish {dish.get('id')}: spice level outside 0-5")
        if dish.get("veg_type") not in {"veg", "egg", "nonveg"}:
            errors.append(f"dish {dish.get('id')}: invalid veg_type")
        if not isinstance(dish.get("allergens"), list):
            errors.append(f"dish {dish.get('id')}: allergens must be an array")
    if len(counts) != 120 or any(counts.get(row["id"]) != 25 for row in restaurants):
        errors.append("dishes: expected exactly 25 dishes per restaurant")
    if any(row.get("price_band") not in {1, 2, 3} for row in restaurants):
        errors.append("restaurants: price_band must be 1, 2, or 3")
    return errors


def main() -> int:
    errors = audit_dataset()
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("Dataset audit passed: 120 restaurants, 3,000 dishes, 40 intents; IDs, links, ranges, and CSV/JSON agree.")
    print("Descriptions and other text fields are untrusted data; absent allergen data is unknown.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
