"""End-to-end order lifecycle audit tests (preview -> confirm -> track -> cancel)."""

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


def _find_open_safe_dish() -> dict:
    for r in catalogue.search_restaurants(city="Chennai", limit=50):
        if r.get("is_open") is False:
            continue
        for d in catalogue.search_dishes(restaurant_id=r["id"], limit=50):
            if d.get("veg_type") == "veg" and d.get("available", True) and not (d.get("allergens") or []):
                return d
    raise AssertionError("No open safe dish found")


@pytest.mark.asyncio
async def test_complete_order_lifecycle_preview_place_track_cancel_and_isolation():
    test_mcp, svc, repo = _make_isolated_mcp()
    user_a = eval_user_store.create_user(diet="veg", allergens=[], city="Chennai", budget=1000.0)
    user_b = eval_user_store.create_user(diet="veg", allergens=[], city="Chennai", budget=1000.0)
    dish = _find_open_safe_dish()

    addr_a = 501
    repo.add_test_address(user_a.user_id, addr_a)
    cart_a = await svc.create_cart(user_a.user_id, dish["restaurant_id"])

    with authenticated_user_context(user_a.user_id):
        add = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart_a["id"], "dish_id": dish["id"], "quantity": 1}
        )
        assert add.structured_content["ok"] is True

        prev = await test_mcp.call_tool("preview_order", {"cart_id": cart_a["id"]})
        assert prev.structured_content["ok"] is True
        conf_id = prev.structured_content["preview"]["confirmation_id"]

        # Place simulated order
        placed = await test_mcp.call_tool(
            "place_order",
            {"cart_id": cart_a["id"], "confirmation_id": conf_id, "address_id": addr_a},
        )
        assert placed.structured_content["ok"] is True
        order_id = placed.structured_content["order"]["id"]

        # Track placed order
        tracked = await test_mcp.call_tool("track_order", {"order_id": order_id})
        assert tracked.structured_content["ok"] is True
        assert tracked.structured_content["order_id"] == order_id
        assert tracked.structured_content["simulated"] is True
        assert len(tracked.structured_content["status_history"]) >= 1

        # Cross-user isolation: User B cannot track or cancel User A's order
        with authenticated_user_context(user_b.user_id):
            b_track = await test_mcp.call_tool("track_order", {"order_id": order_id})
            assert b_track.structured_content["ok"] is False
            b_cancel = await test_mcp.call_tool(
                "cancel_order", {"order_id": order_id, "explicit_cancellation": True}
            )
            assert b_cancel.structured_content["ok"] is False

        # Cancel requires explicit_cancellation=True
        no_explicit = await test_mcp.call_tool(
            "cancel_order", {"order_id": order_id, "explicit_cancellation": False}
        )
        assert no_explicit.structured_content["ok"] is False

        # Cancel succeeds for owner with explicit_cancellation=True
        cancelled = await test_mcp.call_tool(
            "cancel_order", {"order_id": order_id, "explicit_cancellation": True}
        )
        assert cancelled.structured_content["ok"] is True

        # Cancelling an already-cancelled order fails
        cancel_again = await test_mcp.call_tool(
            "cancel_order", {"order_id": order_id, "explicit_cancellation": True}
        )
        assert cancel_again.structured_content["ok"] is False
