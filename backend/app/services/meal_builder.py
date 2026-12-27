"""Smart Meal Intelligence: builds safe, budget-respecting meal combinations.

Uses only real available dishes from the catalogue, enforces hard dietary and
allergen restrictions via ``enforce_dish_safety()``, calculates exact menu
totals, and never invents nutrition, ingredients, or portion sizes.
"""

from __future__ import annotations

from typing import Any

from app.policies import PolicyViolation, enforce_dish_safety
from app.services import catalogue


def _is_dish_safe(
    dish: dict[str, Any],
    *,
    user_diet: str | None,
    user_allergens: list[str] | None,
) -> bool:
    try:
        enforce_dish_safety(dish, user_diet=user_diet, user_allergens=user_allergens)
        return True
    except PolicyViolation:
        return False


def build_meal_combinations(
    *,
    city: str | None = None,
    max_budget: float,
    num_people: int = 2,
    user_diet: str | None = None,
    user_allergens: list[str] | None = None,
    max_combos: int = 3,
) -> list[dict[str, Any]]:
    """Build up to ``max_combos`` single-restaurant meal combinations <= ``max_budget``."""
    if max_budget <= 0:
        raise ValueError("max_budget must be > 0")
    if num_people < 1:
        raise ValueError("num_people must be >= 1")

    restaurants = catalogue.search_restaurants(
        city=city,
        diet=user_diet,
        max_budget=max_budget,
        limit=100,
    )
    combos: list[dict[str, Any]] = []

    for rest in restaurants:
        if rest.get("is_open") is False:
            continue
        menu = catalogue.search_dishes(restaurant_id=rest["id"], limit=100)
        safe_dishes = [
            d
            for d in menu
            if d.get("available", True)
            and _is_dish_safe(d, user_diet=user_diet, user_allergens=user_allergens)
        ]
        if len(safe_dishes) < num_people:
            continue

        # Sort by rating desc, then price asc for strong value within budget.
        ranked = sorted(
            safe_dishes,
            key=lambda d: (-float(d.get("rating") or 0.0), float(d["price"])),
        )

        # Pick `num_people` distinct dishes whose exact sum fits within max_budget.
        selected: list[dict[str, Any]] = []
        running_total = 0.0
        for dish in ranked:
            price = float(dish["price"])
            if running_total + price <= max_budget:
                selected.append(dish)
                running_total += price
                if len(selected) == num_people:
                    break

        if len(selected) < num_people:
            continue

        selected_ids = {d["id"] for d in selected}
        alternatives = [
            {
                "dish_id": d["id"],
                "name": d["name"],
                "price": float(d["price"]),
                "veg_type": d.get("veg_type"),
                "rating": d.get("rating"),
            }
            for d in ranked
            if d["id"] not in selected_ids and float(d["price"]) <= max_budget
        ][:5]

        items = [
            {
                "dish_id": d["id"],
                "name": d["name"],
                "quantity": 1,
                "unit_price": float(d["price"]),
                "line_total": float(d["price"]),
                "veg_type": d.get("veg_type"),
                "rating": d.get("rating"),
            }
            for d in selected
        ]
        total = round(sum(i["line_total"] for i in items), 2)
        combos.append({
            "restaurant_id": rest["id"],
            "restaurant_name": rest["name"],
            "city": rest["city"],
            "cuisine": rest["cuisine"],
            "rating": rest.get("rating"),
            "items": items,
            "total": total,
            "max_budget": float(max_budget),
            "remaining_budget": round(float(max_budget) - total, 2),
            "diet_enforced": user_diet,
            "allergens_excluded": list(user_allergens or []),
            "alternatives": alternatives,
            "explanation": (
                f"{len(items)} available dishes from {rest['name']} ({rest['city']}) "
                f"totaling ₹{total:.2f} (within ₹{float(max_budget):.2f} budget)."
            ),
            "warning": "Allergen and ingredient information is incomplete; not certified safe.",
        })
        if len(combos) >= max_combos:
            break

    return combos


def replace_dish_in_combo(
    combo: dict[str, Any],
    *,
    old_dish_id: str,
    new_dish_id: str,
    user_diet: str | None = None,
    user_allergens: list[str] | None = None,
) -> dict[str, Any]:
    """Replace one dish in a combination while enforcing safety and exact totals."""
    new_dish = catalogue.get_dish(new_dish_id)
    if new_dish is None:
        raise LookupError(f"Dish '{new_dish_id}' not found.")
    if new_dish.get("restaurant_id") != combo.get("restaurant_id"):
        raise ValueError("Replacement dish must belong to the same restaurant.")
    if not new_dish.get("available", True):
        raise ValueError(f"Dish '{new_dish_id}' is currently unavailable.")
    enforce_dish_safety(new_dish, user_diet=user_diet, user_allergens=user_allergens)

    updated_items: list[dict[str, Any]] = []
    replaced = False
    for item in combo["items"]:
        if item["dish_id"] == old_dish_id and not replaced:
            updated_items.append({
                "dish_id": new_dish["id"],
                "name": new_dish["name"],
                "quantity": item["quantity"],
                "unit_price": float(new_dish["price"]),
                "line_total": round(float(new_dish["price"]) * int(item["quantity"]), 2),
                "veg_type": new_dish.get("veg_type"),
                "rating": new_dish.get("rating"),
            })
            replaced = True
        else:
            updated_items.append(dict(item))
    if not replaced:
        raise LookupError(f"Dish '{old_dish_id}' is not in the selected combination.")

    new_total = round(sum(float(i["line_total"]) for i in updated_items), 2)
    max_budget = float(combo["max_budget"])
    return {
        **combo,
        "items": updated_items,
        "total": new_total,
        "remaining_budget": round(max_budget - new_total, 2),
        "explanation": (
            f"Replaced '{old_dish_id}' with '{new_dish['name']}' "
            f"(new total ₹{new_total:.2f} vs ₹{max_budget:.2f} budget)."
        ),
    }
