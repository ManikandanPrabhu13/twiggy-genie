"""Regression tests for authenticated address endpoints and checkout safety."""

from __future__ import annotations

from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from app.core.auth import eval_user_store
from app.main import app
from app.mcp import create_mcp_server
from app.mcp.auth import authenticated_user_context
from app.services import catalogue
from app.services.commerce import CommerceService, MemoryRepository


def test_addresses_endpoint_requires_bearer_auth():
    client = TestClient(app)
    resp = client.get("/api/addresses")
    assert resp.status_code == 401

    resp_bad = client.get("/api/addresses", headers={"Authorization": "Bearer invalid.token"})
    assert resp_bad.status_code == 401

    resp_post = client.post(
        "/api/addresses",
        json={"label": "Home", "address_line1": "12 Main St", "city": "Chennai"},
    )
    assert resp_post.status_code == 401


def test_addresses_endpoint_returns_list_for_authenticated_user():
    client = TestClient(app)
    tok = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Chennai",
            "budget": 500,
            "address": "12 Main St",
        },
    )
    assert tok.status_code == 200
    token = tok.json()["token"]
    resp = client.get("/api/addresses", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_user_cannot_checkout_with_another_users_address_id():
    repo = MemoryRepository()
    svc = CommerceService(repo)

    @asynccontextmanager
    async def factory():
        yield svc

    test_mcp = create_mcp_server(commerce_service_factory=factory, enable_http_auth=False)
    user_a = eval_user_store.create_user(diet="veg", allergens=[], city="Chennai", budget=1000.0)
    user_b = eval_user_store.create_user(diet="veg", allergens=[], city="Chennai", budget=1000.0)
    repo.add_test_address(user_a.user_id, 701)
    repo.add_test_address(user_b.user_id, 702)

    dish = next(
        d
        for r in catalogue.search_restaurants(city="Chennai", limit=50)
        if r.get("is_open") is not False
        for d in catalogue.search_dishes(restaurant_id=r["id"], limit=50)
        if d.get("veg_type") == "veg" and d.get("available", True) and not (d.get("allergens") or [])
    )
    cart_a = await svc.create_cart(user_a.user_id, dish["restaurant_id"])

    with authenticated_user_context(user_a.user_id):
        add = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart_a["id"], "dish_id": dish["id"], "quantity": 1}
        )
        assert add.structured_content["ok"] is True
        prev = await test_mcp.call_tool("preview_order", {"cart_id": cart_a["id"]})
        assert prev.structured_content["ok"] is True
        conf_id = prev.structured_content["preview"]["confirmation_id"]

        # Using User B's address ID (702) MUST fail.
        wrong_addr = await test_mcp.call_tool(
            "place_order",
            {"cart_id": cart_a["id"], "confirmation_id": conf_id, "address_id": 702},
        )
        assert wrong_addr.structured_content["ok"] is False

        # Using User A's own address ID (701) succeeds in isolated MemoryRepository.
        ok_addr = await test_mcp.call_tool(
            "place_order",
            {"cart_id": cart_a["id"], "confirmation_id": conf_id, "address_id": 701},
        )
        assert ok_addr.structured_content["ok"] is True
