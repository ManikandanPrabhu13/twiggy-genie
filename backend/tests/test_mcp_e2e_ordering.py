"""Phase 7C — End-to-end ordering validation over real Streamable HTTP /mcp.

Uses an explicitly isolated MemoryRepository injected strictly for tests;
does NOT claim live PostgreSQL persistence.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI

from app.core.auth import create_bearer_token, eval_user_store
from app.core.guardrails import confirmation_store
from app.mcp import create_mcp_server
from app.services import catalogue
from app.services.commerce import CommerceService, MemoryRepository

MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


async def _rpc_tool(
    client: httpx.AsyncClient, token: str, tool_name: str, arguments: dict, req_id: int = 1
) -> dict:
    resp = await client.post(
        "/mcp/",
        headers={**MCP_HEADERS, "Authorization": f"Bearer {token}"},
        json={
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "result" in body, body
    return json.loads(body["result"]["content"][0]["text"])


@pytest.mark.asyncio
async def test_e2e_mcp_http_full_ordering_and_negative_cases():
    repo = MemoryRepository()
    svc = CommerceService(repo)

    @asynccontextmanager
    async def factory():
        yield svc

    test_mcp = create_mcp_server(commerce_service_factory=factory, enable_http_auth=True)
    mcp_http = test_mcp.streamable_http_app(
        streamable_http_path="/", stateless_http=True, json_response=True
    )
    test_app = FastAPI(lifespan=lambda _a: test_mcp.session_manager.run())
    test_app.mount("/mcp", mcp_http)

    # Find a real open restaurant with a veg dish and a real nonveg dish
    open_rest = next(r for r in catalogue.RESTAURANTS if r["is_open"])
    closed_rest = next(r for r in catalogue.RESTAURANTS if not r["is_open"])
    open_menu = catalogue.DISHES_BY_RESTAURANT[open_rest["id"]]
    veg_dish = next(d for d in open_menu if d["veg_type"] == "veg" and not d["allergens"])
    nonveg_dish = next(
        (d for d in catalogue.DISHES if d["veg_type"] == "nonveg"), None
    )
    allergen_dish = next(
        (d for d in open_menu if d["veg_type"] == "veg" and d["allergens"]), None
    )

    # Create isolated users
    user_a = eval_user_store.create_user(
        diet="veg",
        allergens=list(allergen_dish["allergens"]) if allergen_dish else ["peanut"],
        city=open_rest["city"],
        budget=5000,
    )
    user_b = eval_user_store.create_user(diet="nonveg", allergens=[], city=open_rest["city"], budget=5000)
    token_a = create_bearer_token(user_a.user_id)
    token_b = create_bearer_token(user_b.user_id)
    repo.add_test_address(user_a.user_id, 101)
    repo.add_test_address(user_b.user_id, 202)

    cart_a = await svc.create_cart(user_a.user_id, open_rest["id"])
    cart_b = await svc.create_cart(user_b.user_id, open_rest["id"])
    cid_a = cart_a["id"]
    cid_b = cart_b["id"]

    async with test_mcp.session_manager.run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=test_app), base_url="http://localhost:8000"
        ) as c:
            # 1. search_restaurants
            sr = await _rpc_tool(c, token_a, "search_restaurants", {"city": open_rest["city"], "limit": 5})
            assert sr["ok"] is True and sr["items"]

            # 2. get_menu
            gm = await _rpc_tool(c, token_a, "get_menu", {"restaurant_id": open_rest["id"], "limit": 10})
            assert gm["ok"] is True and gm["items"]

            # 3. Allergen violation rejected using authenticated profile
            if allergen_dish is not None:
                bad_alg = await _rpc_tool(
                    c, token_a, "add_to_cart", {"cart_id": cid_a, "dish_id": allergen_dish["id"], "quantity": 1}
                )
                assert bad_alg["ok"] is False
                assert bad_alg["error"]["code"] == "allergen_violation"

            # 4. Diet violation rejected using authenticated profile
            if nonveg_dish is not None:
                bad_diet = await _rpc_tool(
                    c, token_a, "add_to_cart", {"cart_id": cid_a, "dish_id": nonveg_dish["id"], "quantity": 1}
                )
                assert bad_diet["ok"] is False
                assert bad_diet["error"]["code"] == "diet_violation"

            # 5. Valid add_to_cart + view_cart
            added = await _rpc_tool(
                c, token_a, "add_to_cart", {"cart_id": cid_a, "dish_id": veg_dish["id"], "quantity": 1}
            )
            assert added["ok"] is True
            viewed = await _rpc_tool(c, token_a, "view_cart", {"cart_id": cid_a})
            assert viewed["ok"] is True and len(viewed["cart"]["items"]) == 1

            # 6. preview_order
            preview = await _rpc_tool(c, token_a, "preview_order", {"cart_id": cid_a})
            assert preview["ok"] is True
            conf_id = preview["preview"]["confirmation_id"]
            assert preview["preview"]["order_created"] is False

            # 7. Attempt place_order without valid confirmation -> rejected
            no_conf = await _rpc_tool(
                c, token_a, "place_order", {"cart_id": cid_a, "confirmation_id": "", "address_id": 101}
            )
            assert no_conf["ok"] is False

            # 8. Expired confirmation -> rejected
            exp = confirmation_store.issue(
                user_id=user_a.user_id, cart_id=cid_a, total=float(preview["preview"]["total"]), ttl_seconds=-1
            )
            r_exp = await _rpc_tool(
                c, token_a, "place_order", {"cart_id": cid_a, "confirmation_id": exp.confirmation_id, "address_id": 101}
            )
            assert r_exp["ok"] is False

            # 9. Valid place_order -> succeeds
            placed = await _rpc_tool(
                c, token_a, "place_order", {"cart_id": cid_a, "confirmation_id": conf_id, "address_id": 101}
            )
            assert placed["ok"] is True and placed["order"]["status"] == "placed"
            oid_a = placed["order"]["id"]

            # 10. Reused confirmation -> rejected
            reused = await _rpc_tool(
                c, token_a, "place_order", {"cart_id": cid_a, "confirmation_id": conf_id, "address_id": 101}
            )
            assert reused["ok"] is False

            # 11. track_order
            tracked = await _rpc_tool(c, token_a, "track_order", {"order_id": oid_a})
            assert tracked["ok"] is True and tracked["status"] == "placed"

            # 12. User B cannot access User A's order or cart
            cross_order = await _rpc_tool(c, token_b, "track_order", {"order_id": oid_a})
            assert cross_order["ok"] is False and cross_order["error"]["status_code"] == 403
            cross_cart = await _rpc_tool(c, token_b, "view_cart", {"cart_id": cid_a})
            assert cross_cart["ok"] is False and cross_cart["error"]["status_code"] == 403

            # 13. cancel_order (explicit)
            cancelled = await _rpc_tool(
                c, token_a, "cancel_order", {"order_id": oid_a, "explicit_cancellation": True}
            )
            assert cancelled["ok"] is True and cancelled["order"]["status"] == "cancelled"

            # 14. Closed restaurant rejected at cart creation
            with pytest.raises(Exception):
                await svc.create_cart(user_b.user_id, closed_rest["id"])

            # 15. High-value (> ₹2,000) order requires high_value_confirmed=True
            # and does NOT burn the confirmation_id on the rejected attempt
            hv_qty = max(2, int(2100 // max(float(veg_dish["price"]), 1)) + 1)
            hv_added = await _rpc_tool(
                c, token_b, "add_to_cart", {"cart_id": cid_b, "dish_id": veg_dish["id"], "quantity": min(hv_qty, 50)}
            )
            assert hv_added["ok"] is True
            hv_prev = await _rpc_tool(c, token_b, "preview_order", {"cart_id": cid_b})
            assert hv_prev["ok"] is True
            if float(hv_prev["preview"]["total"]) > 2000.0:
                hv_conf = hv_prev["preview"]["confirmation_id"]
                hv_denied = await _rpc_tool(
                    c,
                    token_b,
                    "place_order",
                    {"cart_id": cid_b, "confirmation_id": hv_conf, "address_id": 202, "high_value_confirmed": False},
                )
                assert hv_denied["ok"] is False
                assert hv_denied["error"]["code"] == "high_value_confirmation_required"
                # Retrying with explicit high_value_confirmed=True succeeds because token wasn't burned!
                hv_ok = await _rpc_tool(
                    c,
                    token_b,
                    "place_order",
                    {"cart_id": cid_b, "confirmation_id": hv_conf, "address_id": 202, "high_value_confirmed": True},
                )
                assert hv_ok["ok"] is True


@pytest.mark.asyncio
async def test_legacy_mcp_tools_block_cross_user_override_over_http():
    """Explicit HTTP-level regression test for all 9 legacy user-scoped MCP tools."""
    repo = MemoryRepository()
    svc = CommerceService(repo)

    @asynccontextmanager
    async def factory():
        yield svc

    test_mcp = create_mcp_server(commerce_service_factory=factory, enable_http_auth=True)
    mcp_http = test_mcp.streamable_http_app(
        streamable_http_path="/", stateless_http=True, json_response=True
    )
    test_app = FastAPI(lifespan=lambda _a: test_mcp.session_manager.run())
    test_app.mount("/mcp", mcp_http)

    open_rest = next(r for r in catalogue.RESTAURANTS if r["is_open"])
    veg_dish = next(
        d for d in catalogue.DISHES_BY_RESTAURANT[open_rest["id"]] if d["veg_type"] == "veg"
    )

    user_a = eval_user_store.create_user(diet="veg", allergens=[], city=open_rest["city"], budget=2000)
    user_b = eval_user_store.create_user(diet="veg", allergens=[], city=open_rest["city"], budget=2000)
    token_a = create_bearer_token(user_a.user_id)
    token_b = create_bearer_token(user_b.user_id)
    repo.add_test_address(user_a.user_id, 301)
    repo.add_test_address(user_b.user_id, 302)

    cart_b = await svc.create_cart(user_b.user_id, open_rest["id"])
    await svc.add(user_b.user_id, cart_b["id"], veg_dish["id"], 1)
    item_b_id = (await svc.cart(user_b.user_id, cart_b["id"]))["items"][0]["id"]

    # Separate cart for User B's order so cart_b remains OPEN for mutation tests.
    order_cart_b = await svc.create_cart(user_b.user_id, open_rest["id"])
    await svc.add(user_b.user_id, order_cart_b["id"], veg_dish["id"], 1)
    order_b = await svc.confirm(user_b.user_id, order_cart_b["id"], "legacy-ord-b-001", True, 302)

    legacy_attempts = [
        ("create_cart", {"user_id": user_b.user_id, "restaurant_id": open_rest["id"]}),
        ("get_cart", {"user_id": user_b.user_id, "cart_id": cart_b["id"]}),
        ("add_cart_item", {"user_id": user_b.user_id, "cart_id": cart_b["id"], "dish_id": veg_dish["id"], "quantity": 2}),
        ("update_cart_item", {"user_id": user_b.user_id, "cart_id": cart_b["id"], "item_id": item_b_id, "quantity": 5}),
        ("remove_cart_item", {"user_id": user_b.user_id, "cart_id": cart_b["id"], "item_id": item_b_id}),
        ("preview_checkout", {"user_id": user_b.user_id, "cart_id": cart_b["id"]}),
        ("confirm_order", {"user_id": user_b.user_id, "cart_id": cart_b["id"], "idempotency_key": "attacker-key-1", "explicit_confirmation": True, "address_id": 302}),
        ("get_order", {"user_id": user_b.user_id, "order_id": order_b["id"]}),
        ("get_order_tracking", {"user_id": user_b.user_id, "order_id": order_b["id"]}),
    ]

    async with test_mcp.session_manager.run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=test_app), base_url="http://localhost:8000"
        ) as c:
            # 1. Unauthenticated HTTP request must fail with 401
            unauth = await c.post(
                "/mcp/",
                headers=MCP_HEADERS,
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_cart", "arguments": {"user_id": user_b.user_id, "cart_id": cart_b["id"]}}},
            )
            assert unauth.status_code == 401

            # 2. User A attempting to supply User B's user_id must fail with 403 on all 9 legacy tools
            for idx, (tool_name, args) in enumerate(legacy_attempts, start=2):
                res = await _rpc_tool(c, token_a, tool_name, args, req_id=idx)
                assert res["ok"] is False, f"{tool_name} unexpectedly succeeded for cross-user call"
                assert res["error"]["status_code"] == 403, f"{tool_name} returned {res['error']}"
                assert res["error"]["code"] == "forbidden_user_override"

            # 3. Verify User B's cart and order remain completely unchanged
            still_b_cart = await _rpc_tool(
                c, token_b, "get_cart", {"user_id": user_b.user_id, "cart_id": cart_b["id"]}, req_id=20
            )
            assert still_b_cart["ok"] is True
            assert len(still_b_cart["cart"]["items"]) == 1
            assert still_b_cart["cart"]["items"][0]["quantity"] == 1

            still_b_order = await _rpc_tool(
                c, token_b, "get_order", {"user_id": user_b.user_id, "order_id": order_b["id"]}, req_id=21
            )
            assert still_b_order["ok"] is True
            assert still_b_order["order"]["id"] == order_b["id"]
            assert still_b_order["order"]["status"] == "placed"

            # 4. Verify all 8 required competition tools remain registered
            tools_res = await c.post(
                "/mcp/",
                headers={**MCP_HEADERS, "Authorization": f"Bearer {token_b}"},
                json={"jsonrpc": "2.0", "id": 22, "method": "tools/list", "params": {}},
            )
            assert tools_res.status_code == 200
            registered = {t["name"] for t in tools_res.json()["result"]["tools"]}
            assert {
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            } <= registered
