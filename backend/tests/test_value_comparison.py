"""Tests for Explainable Best-Value Comparison service."""

from __future__ import annotations

import pytest

from app.services.value_comparison import compare_best_value_dishes


def test_compare_chicken_biryani_under_400_with_eta():
    result = compare_best_value_dishes(
        query="biryani",
        city="Chennai",
        max_budget=400.0,
        user_diet="nonveg",
        user_allergens=[],
        delivery_lat=13.0827,
        delivery_lng=80.2707,
    )
    assert result["count"] > 0
    assert result["eta_available"] is True
    assert result["scoring_formula"]
    for c in result["candidates"]:
        assert c["city"] == "Chennai"
        assert c["price"] <= 400.0
    assert result["picks"]["cheapest"]["price"] == min(c["price"] for c in result["candidates"] + [result["picks"]["cheapest"]])
    assert result["picks"]["fastest"]["eta"] is not None
    assert result["picks"]["best_value"]["rating_per_rupee"] is not None


def test_compare_without_coords_never_invents_eta():
    result = compare_best_value_dishes(
        query="biryani",
        city="Chennai",
        max_budget=400.0,
        user_diet="veg",
        user_allergens=[],
    )
    assert result["eta_available"] is False
    assert result["picks"]["fastest"] is None
    for c in result["candidates"]:
        assert c["veg_type"] == "veg"
        assert c["eta"] is None


@pytest.mark.asyncio
async def test_mcp_compare_best_value_enforces_auth_profile():
    import pytest as _pt  # noqa: F401
    from app.core.auth import eval_user_store
    from app.mcp import create_mcp_server
    from app.mcp.auth import authenticated_user_context

    test_mcp = create_mcp_server(enable_http_auth=False)
    user = eval_user_store.create_user(
        diet="veg",
        allergens=[],
        city="Chennai",
        budget=400.0,
        lat=13.0827,
        lng=80.2707,
    )

    with authenticated_user_context(user.user_id):
        res = await test_mcp.call_tool(
            "compare_best_value",
            {"query": "biryani", "city": "Chennai", "max_budget": 400.0, "limit": 5},
        )
        data = res.structured_content
        assert data["ok"] is True
        assert data["diet_applied"] == "veg"
        assert data["eta_available"] is True
        assert data["scoring_formula"]
        for c in data["candidates"]:
            assert c["veg_type"] == "veg"
            assert c["price"] <= 400.0
