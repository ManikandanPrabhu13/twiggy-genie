"""Tests for Smart Meal Intelligence (combo building, safety, and dish replacement)."""

from __future__ import annotations

import pytest

from app.policies import PolicyViolation
from app.services.meal_builder import build_meal_combinations, replace_dish_in_combo


def test_build_nonveg_dinner_for_two_under_700():
    combos = build_meal_combinations(
        city="Bengaluru",
        max_budget=700.0,
        num_people=2,
        user_diet="nonveg",
        user_allergens=[],
        max_combos=2,
    )
    assert len(combos) >= 1
    for combo in combos:
        assert combo["city"] == "Bengaluru"
        assert len(combo["items"]) == 2
        expected_total = round(sum(i["line_total"] for i in combo["items"]), 2)
        assert combo["total"] == expected_total
        assert combo["total"] <= 700.0
        assert combo["remaining_budget"] >= 0.0
        assert combo["explanation"]
        assert "not certified safe" in combo["warning"].lower()


def test_build_veg_combo_excludes_nonveg_dishes():
    combos = build_meal_combinations(
        city="Chennai",
        max_budget=800.0,
        num_people=2,
        user_diet="veg",
        user_allergens=[],
        max_combos=2,
    )
    assert len(combos) >= 1
    for combo in combos:
        for item in combo["items"]:
            assert item["veg_type"] == "veg"


def test_replace_dish_in_combo_updates_total_and_enforces_safety():
    combos = build_meal_combinations(
        city="Bengaluru",
        max_budget=700.0,
        num_people=2,
        user_diet="veg",
        user_allergens=[],
        max_combos=1,
    )
    assert combos
    combo = combos[0]
    assert combo["alternatives"]
    alt = combo["alternatives"][0]
    old_id = combo["items"][0]["dish_id"]

    updated = replace_dish_in_combo(
        combo,
        old_dish_id=old_id,
        new_dish_id=alt["dish_id"],
        user_diet="veg",
        user_allergens=[],
    )
    assert any(i["dish_id"] == alt["dish_id"] for i in updated["items"])
    assert updated["total"] == round(sum(i["line_total"] for i in updated["items"]), 2)


def test_replace_dish_rejects_allergen_violation():
    from app.services import catalogue

    combos = build_meal_combinations(
        city="Chennai",
        max_budget=800.0,
        num_people=2,
        user_diet="nonveg",
        user_allergens=[],
        max_combos=1,
    )
    combo = combos[0]
    rest_menu = catalogue.search_dishes(restaurant_id=combo["restaurant_id"], limit=100)
    dairy_dish = next(
        (d for d in rest_menu if "dairy" in [a.lower() for a in (d.get("allergens") or [])]),
        None,
    )
    if dairy_dish is None:
        pytest.skip("No dairy dish at selected restaurant")
    with pytest.raises(PolicyViolation):
        replace_dish_in_combo(
            combo,
            old_dish_id=combo["items"][0]["dish_id"],
            new_dish_id=dairy_dish["id"],
            user_diet="nonveg",
            user_allergens=["dairy"],
        )


@pytest.mark.asyncio
async def test_mcp_build_meal_combo_enforces_authenticated_profile():
    from app.core.auth import eval_user_store
    from app.mcp import create_mcp_server
    from app.mcp.auth import authenticated_user_context

    test_mcp = create_mcp_server(enable_http_auth=False)
    user = eval_user_store.create_user(
        diet="veg",
        allergens=[],
        city="Chennai",
        budget=700.0,
    )

    with authenticated_user_context(user.user_id):
        res = await test_mcp.call_tool(
            "build_meal_combo",
            {"max_budget": 700.0, "city": "Chennai", "num_people": 2, "max_combos": 2},
        )
        data = res.structured_content
        assert data["ok"] is True
        assert data["diet_applied"] == "veg"
        assert data["count"] >= 1
        for combo in data["combos"]:
            assert combo["total"] <= 700.0
            for item in combo["items"]:
                assert item["veg_type"] == "veg"
