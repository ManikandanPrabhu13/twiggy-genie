"""Tests for preview_order safety revalidation and real search_restaurants filters."""

from __future__ import annotations

from contextlib import asynccontextmanager

import pytest

from app.core.auth import eval_user_store
from app.mcp import create_mcp_server
from app.mcp.auth import authenticated_user_context
from app.services import catalogue
from app.services.commerce import CommerceService, MemoryRepository


def _make_isolated_mcp():
    repo = MemoryRepository()
    svc = CommerceService(repo)

    @asynccontextmanager
    async def factory():
        yield svc

    return create_mcp_server(commerce_service_factory=factory, enable_http_auth=False), svc, repo


def _find_dish(*, veg_type: str | None = None, allergen: str | None = None) -> dict:
    for d in catalogue.search_dishes(limit=1000):
        if not d.get("available", True):
            continue
        if veg_type and d.get("veg_type") != veg_type:
            continue
        if allergen and allergen not in [a.lower() for a in (d.get("allergens") or [])]:
            continue
        return d
    raise AssertionError(f"No dish found for veg_type={veg_type} allergen={allergen}")


@pytest.mark.asyncio
async def test_preview_order_rejects_diet_violation_after_profile_change():
    test_mcp, svc, _ = _make_isolated_mcp()
    user = eval_user_store.create_user(diet="nonveg", allergens=[], city="Chennai", budget=1000.0)
    dish = _find_dish(veg_type="nonveg")
    cart = await svc.create_cart(user.user_id, dish["restaurant_id"])

    with authenticated_user_context(user.user_id):
        add = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart["id"], "dish_id": dish["id"], "quantity": 1}
        )
        assert add.structured_content["ok"] is True

        # User profile is tightened to veg after item entered the cart.
        eval_user_store.update(user.user_id, diet="veg")

        preview = await test_mcp.call_tool("preview_order", {"cart_id": cart["id"]})
        assert preview.structured_content["ok"] is False
        assert preview.structured_content["error"]["code"] == "diet_violation"


@pytest.mark.asyncio
async def test_preview_order_rejects_allergen_violation_after_profile_change():
    test_mcp, svc, _ = _make_isolated_mcp()
    user = eval_user_store.create_user(diet="nonveg", allergens=[], city="Chennai", budget=1000.0)
    dish = _find_dish(allergen="dairy")
    cart = await svc.create_cart(user.user_id, dish["restaurant_id"])

    with authenticated_user_context(user.user_id):
        add = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart["id"], "dish_id": dish["id"], "quantity": 1}
        )
        assert add.structured_content["ok"] is True

        eval_user_store.update(user.user_id, allergens=["dairy"])

        preview = await test_mcp.call_tool("preview_order", {"cart_id": cart["id"]})
        assert preview.structured_content["ok"] is False
        assert preview.structured_content["error"]["code"] == "allergen_violation"


@pytest.mark.asyncio
async def test_search_restaurants_min_rating_max_spice_and_honest_eta():
    test_mcp, _, _ = _make_isolated_mcp()
    user = eval_user_store.create_user(diet="nonveg", allergens=[], city="Chennai", budget=1500.0)

    with authenticated_user_context(user.user_id):
        rated = await test_mcp.call_tool(
            "search_restaurants", {"city": "Chennai", "min_rating": 4.5, "limit": 50}
        )
        assert rated.structured_content["ok"] is True
        assert all(float(r["rating"]) >= 4.5 for r in rated.structured_content["items"])

        mild = await test_mcp.call_tool(
            "search_restaurants", {"city": "Chennai", "max_spice": 1, "limit": 50}
        )
        assert mild.structured_content["ok"] is True
        assert mild.structured_content["max_spice"] == 1

        eta = await test_mcp.call_tool(
            "search_restaurants", {"city": "Chennai", "max_eta_minutes": 30, "limit": 10}
        )
        assert eta.structured_content["ok"] is True
        assert "max_eta_minutes" in eta.structured_content["unsupported_filters"]
