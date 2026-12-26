"""Phase 7 competition contract tests (M1, M2, M3, M5)."""

from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager

import httpx
import pytest

from app.api.commerce import get_service
from app.core.auth import create_bearer_token, eval_user_store, verify_bearer_token
from app.core.guardrails import confirmation_store, estimate_eta_minutes
from app.main import app
from app.mcp import authenticated_user_context, create_mcp_server, mcp
from app.policies import (
    PolicyViolation,
    enforce_dish_safety,
    require_high_value_confirmation,
)
from app.services import catalogue
from app.services.commerce import CommerceService, MemoryRepository


async def _call(server, name: str, args: dict) -> dict:
    result = await server.call_tool(name, args)
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        return structured
    content = getattr(result, "content", None)
    if content and getattr(content[0], "text", None):
        return json.loads(content[0].text)
    raise AssertionError(f"Unexpected MCP result: {result!r}")


# ── M1: Auth & POST /api/eval/token ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_m1_eval_token_and_profile_isolation():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        res = await c.post(
            "/api/eval/token",
            json={
                "diet": "jain",
                "allergens": ["peanut", "dairy"],
                "city": "Pune",
                "budget": 500,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert list(data.keys()) == ["token"]
        assert isinstance(data["token"], str) and data["token"]

        headers = {"Authorization": f"Bearer {data['token']}"}
        prof = await c.get("/api/profile", headers=headers)
        assert prof.status_code == 200
        assert prof.json()["diet"] == "jain"
        assert prof.json()["allergens"] == ["dairy", "peanut"]

        updated = await c.put("/api/profile", headers=headers, json={"budget": 750})
        assert updated.status_code == 200 and updated.json()["budget"] == 750.0

        # Unknown token subject must return 404 on both GET and PUT without creating a profile.
        unknown_token = create_bearer_token(999999)
        assert (
            await c.get("/api/profile", headers={"Authorization": f"Bearer {unknown_token}"})
        ).status_code == 404
        assert (
            await c.put(
                "/api/profile",
                headers={"Authorization": f"Bearer {unknown_token}"},
                json={"budget": 100},
            )
        ).status_code == 404
        assert (
            await c.get("/api/profile", headers={"Authorization": f"Bearer {unknown_token}"})
        ).status_code == 404

        # Missing/bad bearer token rejected
        assert (await c.get("/api/profile")).status_code == 401
        assert (
            await c.get("/api/profile", headers={"Authorization": "Bearer bad.token"})
        ).status_code == 401


def test_production_secret_key_validation():
    from app.core.config import Settings

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(APP_ENV="production", SECRET_KEY="change-me-to-a-strong-secret")
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(APP_ENV="production", SECRET_KEY="short")
    ok = Settings(
        APP_ENV="production",
        SECRET_KEY="a" * 40,
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/twiggy_genie",
    )
    assert ok.app_env == "production"


def test_cart_fingerprint_rejects_same_total_changed_contents():
    from app.core.guardrails import cart_fingerprint

    cart_a = {"restaurant_id": "R001", "items": [{"dish_id": "D0001", "quantity": 1, "unit_price": 200.0}], "total": 200.0}
    cart_b = {"restaurant_id": "R001", "items": [{"dish_id": "D0002", "quantity": 1, "unit_price": 200.0}], "total": 200.0}
    assert cart_fingerprint(cart_a) != cart_fingerprint(cart_b)

    rec = confirmation_store.issue(user_id=41, cart_id=1, total=200.0, fingerprint=cart_fingerprint(cart_a))
    with pytest.raises(ValueError, match="contents or pricing changed"):
        confirmation_store.consume(rec.confirmation_id, user_id=41, cart_id=1, expected_total=200.0, expected_fingerprint=cart_fingerprint(cart_b))


def test_m1_expired_bearer_token_rejected():
    token = create_bearer_token(123, ttl_seconds=-10)
    with pytest.raises(ValueError, match="expired"):
        verify_bearer_token(token)


# ── M2: ETA calculation & order lifecycle simulator ──────────────────────────

def test_m2_eta_includes_prep_and_distance_travel():
    eta = estimate_eta_minutes(
        prep_minutes=20,
        restaurant_lat=18.5204,
        restaurant_lng=73.8567,
        user_lat=18.5604,
        user_lng=73.8567,
    )
    assert eta["prep_minutes"] == 20
    assert eta["distance_km"] > 4.0
    assert eta["travel_minutes"] > 0
    assert eta["eta_minutes"] == eta["prep_minutes"] + eta["travel_minutes"]


@pytest.mark.asyncio
async def test_m2_order_lifecycle_simulator_advance_route():
    repo = MemoryRepository()
    repo.add_test_address(41, 501)
    svc = CommerceService(repo)

    async def override():
        yield svc

    app.dependency_overrides[get_service] = override
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            h = {"X-User-ID": "41"}
            cart = (await c.post("/api/carts", headers=h, json={"restaurant_id": "R001"})).json()
            await c.post(
                f"/api/carts/{cart['id']}/items",
                headers=h,
                json={"dish_id": "D0001", "quantity": 1},
            )
            order = (
                await c.post(
                    f"/api/carts/{cart['id']}/confirm",
                    headers=h,
                    json={
                        "idempotency_key": "lifecycle-key-1",
                        "explicit_confirmation": True,
                        "address_id": 501,
                    },
                )
            ).json()
            oid = order["id"]
            assert order["status"] == "placed"

            for expected in ("accepted", "preparing", "out_for_delivery", "delivered"):
                step = await c.post(f"/api/orders/{oid}/advance", headers=h)
                assert step.status_code == 200
                assert step.json()["status"] == expected

            # Cannot advance past terminal state DELIVERED
            done = await c.post(f"/api/orders/{oid}/advance", headers=h)
            assert done.status_code == 409
    finally:
        app.dependency_overrides.clear()


# ── M3: Exact 8 MCP tools & confirmation_id contract ─────────────────────────

@pytest.mark.asyncio
async def test_m3_exact_competition_tool_names_registered():
    tools = {t.name for t in await mcp.list_tools()}
    required = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert required <= tools


@pytest.mark.asyncio
async def test_m3_confirmation_id_single_use_and_rejection_cases():
    repo = MemoryRepository()
    svc = CommerceService(repo)
    user_41 = eval_user_store.create_user(diet="nonveg", allergens=[], city="Pune", budget=5000)
    user_99 = eval_user_store.create_user(diet="nonveg", allergens=[], city="Pune", budget=5000)
    repo.add_test_address(user_41.user_id, 501)

    @asynccontextmanager
    async def factory():
        yield svc

    server = create_mcp_server(commerce_service_factory=factory)
    cart = await svc.create_cart(user_41.user_id, "R001")
    cid = cart["id"]

    # add_to_cart + view_cart using trusted server-side auth context (no user_id arg)
    with authenticated_user_context(user_41.user_id):
        added = await _call(
            server, "add_to_cart", {"cart_id": cid, "dish_id": "D0001", "quantity": 1}
        )
        assert added["ok"] is True
        viewed = await _call(server, "view_cart", {"cart_id": cid})
        assert viewed["ok"] is True and len(viewed["cart"]["items"]) == 1

        # Invalid confirmation_id rejected
        bad = await _call(
            server,
            "place_order",
            {"cart_id": cid, "confirmation_id": "conf_does_not_exist", "address_id": 501},
        )
        assert bad["ok"] is False and bad["error"]["code"] == "invalid_confirmation_id"

        # Expired confirmation_id rejected
        expired_rec = confirmation_store.issue(
            user_id=user_41.user_id, cart_id=cid, total=float(viewed["cart"]["subtotal"]), ttl_seconds=-1
        )
        expired = await _call(
            server,
            "place_order",
            {"cart_id": cid, "confirmation_id": expired_rec.confirmation_id, "address_id": 501},
        )
        assert expired["ok"] is False and "expired" in expired["error"]["message"].lower()

        # Valid preview_order -> confirmation_id
        preview = await _call(server, "preview_order", {"cart_id": cid})
        assert preview["ok"] is True
        conf_id = preview["preview"]["confirmation_id"]

    # Mismatched authenticated user rejected
    with authenticated_user_context(user_99.user_id):
        mismatch = await _call(
            server,
            "place_order",
            {"cart_id": cid, "confirmation_id": conf_id, "address_id": 501},
        )
        assert mismatch["ok"] is False

    # Valid owner placement succeeds
    with authenticated_user_context(user_41.user_id):
        placed = await _call(
            server,
            "place_order",
            {"cart_id": cid, "confirmation_id": conf_id, "address_id": 501},
        )
        assert placed["ok"] is True and placed["order"]["status"] == "placed"

        # Reused confirmation_id rejected
        reused = await _call(
            server,
            "place_order",
            {"cart_id": cid, "confirmation_id": conf_id, "address_id": 501},
        )
        assert reused["ok"] is False

        # track_order works
        tracked = await _call(
            server, "track_order", {"order_id": placed["order"]["id"]}
        )
        assert tracked["ok"] is True and tracked["status"] == "placed"


@pytest.mark.asyncio
async def test_phase7b_http_mcp_bearer_auth_and_schema_hardening():
    """Exercise the real HTTP /mcp Streamable HTTP endpoint with Bearer tokens."""
    from fastapi import FastAPI

    repo = MemoryRepository()
    repo.add_test_address(1001, 1)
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

    user_a = eval_user_store.create_user(diet="veg", allergens=["peanut"], city="Pune", budget=500)
    user_b = eval_user_store.create_user(diet="nonveg", allergens=[], city="Pune", budget=500)
    token_a = create_bearer_token(user_a.user_id)
    token_b = create_bearer_token(user_b.user_id)
    expired_token = create_bearer_token(user_a.user_id, ttl_seconds=-10)
    unknown_token = create_bearer_token(888888)

    cart_b = await svc.create_cart(user_b.user_id, "R001")

    rpc_list = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    mcp_headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

    async with test_mcp.session_manager.run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=test_app), base_url="http://localhost:8000"
        ) as c:
            # 1. No Authorization header -> 401
            r_no_auth = await c.post("/mcp/", headers=mcp_headers, json=rpc_list)
            assert r_no_auth.status_code == 401

            # 2. Invalid token -> 401
            r_bad = await c.post(
                "/mcp/",
                headers={**mcp_headers, "Authorization": "Bearer invalid.token.here"},
                json=rpc_list,
            )
            assert r_bad.status_code == 401

            # 3. Expired token -> 401
            r_exp = await c.post(
                "/mcp/",
                headers={**mcp_headers, "Authorization": f"Bearer {expired_token}"},
                json=rpc_list,
            )
            assert r_exp.status_code == 401

            # 4. Unknown user subject -> 401
            r_unk = await c.post(
                "/mcp/",
                headers={**mcp_headers, "Authorization": f"Bearer {unknown_token}"},
                json=rpc_list,
            )
            assert r_unk.status_code == 401

            # 5. Valid token -> 200 and schemas exclude caller-controlled user_id/diet/allergens
            r_ok = await c.post(
                "/mcp/",
                headers={**mcp_headers, "Authorization": f"Bearer {token_a}"},
                json=rpc_list,
            )
            assert r_ok.status_code == 200
            tools = r_ok.json()["result"]["tools"]
            tool_map = {t["name"]: t for t in tools}
            scoped = ("add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order")
            for name in scoped:
                assert name in tool_map
                props = (tool_map[name].get("inputSchema") or {}).get("properties") or {}
                assert "user_id" not in props, f"{name} must not expose user_id"
                assert "user_diet" not in props, f"{name} must not expose user_diet"
                assert "user_allergens" not in props, f"{name} must not expose user_allergens"

            # 6. User A cannot read User B's cart over real HTTP /mcp
            r_cross = await c.post(
                "/mcp/",
                headers={**mcp_headers, "Authorization": f"Bearer {token_a}"},
                json={
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "view_cart", "arguments": {"cart_id": cart_b["id"]}},
                },
            )
            assert r_cross.status_code == 200
            cross_payload = json.loads(r_cross.json()["result"]["content"][0]["text"])
            assert cross_payload["ok"] is False
            assert cross_payload["error"]["status_code"] == 403

            # 7. User B CAN read User B's own cart over real HTTP /mcp
            r_own = await c.post(
                "/mcp/",
                headers={**mcp_headers, "Authorization": f"Bearer {token_b}"},
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "view_cart", "arguments": {"cart_id": cart_b["id"]}},
                },
            )
            assert r_own.status_code == 200
            own_payload = json.loads(r_own.json()["result"]["content"][0]["text"])
            assert own_payload["ok"] is True
            assert own_payload["cart"]["id"] == cart_b["id"]


# ── M5: Code-level guardrails ────────────────────────────────────────────────

def test_m5_allergen_and_diet_enforcement():
    dish_with_peanut = {"id": "D99", "name": "Peanut Curry", "veg_type": "veg", "jain_friendly": True, "allergens": ["peanut"]}
    with pytest.raises(PolicyViolation) as exc:
        enforce_dish_safety(dish_with_peanut, user_diet="veg", user_allergens=["peanut"])
    assert exc.value.code == "allergen_violation"

    nonveg_dish = {"id": "D98", "name": "Chicken Tikka", "veg_type": "nonveg", "jain_friendly": False, "allergens": []}
    with pytest.raises(PolicyViolation) as exc2:
        enforce_dish_safety(nonveg_dish, user_diet="veg", user_allergens=[])
    assert exc2.value.code == "diet_violation"

    non_jain = {"id": "D97", "name": "Onion Pakora", "veg_type": "veg", "jain_friendly": False, "allergens": []}
    with pytest.raises(PolicyViolation) as exc3:
        enforce_dish_safety(non_jain, user_diet="jain", user_allergens=[])
    assert exc3.value.code == "diet_violation"


def test_m5_high_value_order_requires_confirmation():
    with pytest.raises(PolicyViolation) as exc:
        require_high_value_confirmation(2500.0, high_value_confirmed=False)
    assert exc.value.code == "high_value_confirmation_required"
    require_high_value_confirmation(2500.0, high_value_confirmed=True)
    require_high_value_confirmation(500.0, high_value_confirmed=False)
