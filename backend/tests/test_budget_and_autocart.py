"""Focused tests for numeric max_budget filtering and add_to_cart auto-creation."""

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


def _find_open_veg_dish(city: str = "Chennai") -> dict:
    for rest in catalogue.search_restaurants(city=city, limit=50):
        if rest.get("is_open") is False:
            continue
        for dish in catalogue.search_dishes(restaurant_id=rest["id"], limit=50):
            if (
                dish.get("veg_type") == "veg"
                and dish.get("available", True)
                and not (dish.get("allergens") or [])
            ):
                return dish
    raise AssertionError("No open veg dish found")


def _find_nonveg_dish(city: str = "Chennai") -> dict:
    for rest in catalogue.search_restaurants(city=city, limit=50):
        if rest.get("is_open") is False:
            continue
        for dish in catalogue.search_dishes(restaurant_id=rest["id"], limit=50):
            if dish.get("veg_type") == "nonveg" and dish.get("available", True):
                return dish
    raise AssertionError("No open nonveg dish found")


@pytest.mark.asyncio
async def test_search_restaurants_max_budget_chennai_1500_and_strict_exclusion():
    """Verify max_budget uses actual menu dish prices and excludes out-of-budget results."""
    test_mcp, _, _ = _make_isolated_mcp()
    user = eval_user_store.create_user(
        diet="nonveg", allergens=[], city="Chennai", budget=1500.0, address="Chennai"
    )

    with authenticated_user_context(user.user_id):
        res = await test_mcp.call_tool(
            "search_restaurants", {"city": "Chennai", "max_budget": 1500.0, "limit": 50}
        )
        data = res.structured_content
        assert data["ok"] is True
        assert data["max_budget"] == 1500.0
        assert data["budget_basis"] == "menu_dish_prices"
        assert data["count"] > 0
        for r in data["items"]:
            assert r["city"] == "Chennai"
            menu = catalogue.search_dishes(restaurant_id=r["id"], limit=100)
            assert any(float(d["price"]) <= 1500.0 for d in menu)

        # Strict exclusion when max_budget is below every restaurant's cheapest dish.
        empty_res = await test_mcp.call_tool(
            "search_restaurants", {"city": "Chennai", "max_budget": 50.0, "limit": 50}
        )
        assert empty_res.structured_content["ok"] is True
        assert empty_res.structured_content["count"] == 0

        # Negative max_budget rejected.
        neg_res = await test_mcp.call_tool(
            "search_restaurants", {"city": "Chennai", "max_budget": -100.0}
        )
        assert neg_res.structured_content["ok"] is False


@pytest.mark.asyncio
async def test_add_to_cart_auto_creates_cart_and_prevents_orphan_carts():
    """Verify fresh-user auto-cart creation, view_cart match, unsafe dish, and invalid qty."""
    test_mcp, _, repo = _make_isolated_mcp()
    veg_user = eval_user_store.create_user(
        diet="veg", allergens=[], city="Chennai", budget=1000.0, address="Chennai"
    )
    veg_dish = _find_open_veg_dish("Chennai")
    nonveg_dish = _find_nonveg_dish("Chennai")

    with authenticated_user_context(veg_user.user_id):
        # Unsafe (non-veg) dish must fail WITHOUT creating an orphan cart.
        unsafe_res = await test_mcp.call_tool(
            "add_to_cart", {"dish_id": nonveg_dish["id"], "quantity": 1}
        )
        assert unsafe_res.structured_content["ok"] is False
        assert len(repo.carts) == 0

        # Invalid quantity rejected without creating a cart.
        bad_qty = await test_mcp.call_tool(
            "add_to_cart", {"dish_id": veg_dish["id"], "quantity": 0}
        )
        assert bad_qty.structured_content["ok"] is False
        assert len(repo.carts) == 0

        # Valid dish with omitted cart_id auto-creates a cart with exactly 1 item.
        add_res = await test_mcp.call_tool(
            "add_to_cart", {"dish_id": veg_dish["id"], "quantity": 1}
        )
        add_data = add_res.structured_content
        assert add_data["ok"] is True
        cart = add_data["cart"]
        cart_id = cart["id"]
        assert len(cart["items"]) == 1
        assert cart["items"][0]["quantity"] == 1

        # Retrieve cart via view_cart and verify identical cart ID and subtotal.
        view_res = await test_mcp.call_tool("view_cart", {"cart_id": cart_id})
        view_data = view_res.structured_content
        assert view_data["ok"] is True
        assert view_data["cart"]["id"] == cart_id
        assert view_data["cart"]["subtotal"] == cart["subtotal"]
        assert len(view_data["cart"]["items"]) == 1

        # Repeated add to same cart increments quantity without creating a second cart.
        add_again = await test_mcp.call_tool(
            "add_to_cart", {"dish_id": veg_dish["id"], "quantity": 1, "cart_id": cart_id}
        )
        assert add_again.structured_content["ok"] is True
        assert add_again.structured_content["cart"]["id"] == cart_id
        assert add_again.structured_content["cart"]["items"][0]["quantity"] == 2
        assert len(repo.carts) == 1
