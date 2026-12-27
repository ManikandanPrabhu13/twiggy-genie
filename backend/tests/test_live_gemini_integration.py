"""Live Gemini integration & safe ordering verification tests.

Separates:
1. Live Gemini function-calling tests (skipped automatically if GEMINI_API_KEY
   is not configured or is a placeholder, or if the API is unreachable).
2. Always-on safe ordering & security invariant tests using an isolated
   MemoryRepository and isolated evaluation users (never places a real external
   food order).
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import pytest

from app.agent.client import GeminiClient, GeminiUnavailableError
from app.agent.memory import ConversationStore
from app.agent.orchestrator import TwiggyAgent
from app.agent.safety import enforce_agent_tool_policy
from app.core.auth import eval_user_store
from app.core.config import settings
from app.mcp import create_mcp_server
from app.mcp.auth import authenticated_user_context
from app.policies import PolicyViolation
from app.services import catalogue
from app.services.commerce import CommerceService, MemoryRepository


def _make_isolated_mcp() -> tuple:
    repo = MemoryRepository()
    svc = CommerceService(repo)

    @asynccontextmanager
    async def factory():
        yield svc

    return create_mcp_server(commerce_service_factory=factory, enable_http_auth=False), svc, repo


def _make_isolated_user(
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Chennai",
    budget: float = 500.0,
) -> int:
    profile = eval_user_store.create_user(
        diet=diet,
        allergens=allergens or [],
        city=city,
        budget=budget,
        address="12 Test Street, Chennai",
    )
    return profile.user_id


def _find_open_veg_dish(city: str = "Chennai", max_price: float = 500.0) -> tuple[dict, dict]:
    restaurants = catalogue.search_restaurants(city=city, limit=50)
    for rest in restaurants:
        if rest.get("is_open") is False:
            continue
        menu = catalogue.search_dishes(restaurant_id=rest["id"], limit=50)
        for dish in menu:
            if (
                dish.get("veg_type") == "veg"
                and dish.get("available", True)
                and float(dish.get("price", 9999)) <= max_price
                and not (dish.get("allergens") or [])
            ):
                return rest, dish
    raise AssertionError("No open veg dish found for test")


def _find_dish_with_allergen(allergen: str) -> dict:
    for dish in catalogue.search_dishes(limit=500):
        allergens = [a.lower() for a in (dish.get("allergens") or [])]
        if allergen.lower() in allergens:
            return dish
    raise AssertionError(f"No dish found with allergen '{allergen}'")


def _has_live_gemini_key() -> bool:
    client = GeminiClient(model=settings.gemini_model or "gemini-3.5-flash-lite")
    return client.is_configured


@pytest.mark.skipif(
    not _has_live_gemini_key(),
    reason="GEMINI_API_KEY is not configured; live Gemini integration test skipped.",
)
def test_live_gemini_function_calling_cycle():
    """Verify real Gemini request -> function call -> MCP tool -> final response."""

    async def _run():
        test_mcp, _, _ = _make_isolated_mcp()
        user_id = _make_isolated_user(diet="veg", city="Chennai", budget=600.0)
        client = GeminiClient(model=settings.gemini_model or "gemini-3.5-flash-lite")
        agent = TwiggyAgent(
            gemini_client=client,
            mcp_server=test_mcp,
            store=ConversationStore(),
        )
        resp = await agent.handle_message(
            user_id=user_id,
            message=(
                "Search for vegetarian restaurants in Chennai, then check my cart "
                "using view_cart and summarize what you found."
            ),
        )
        assert resp.reply.strip()
        called_names = [tc["name"] for tc in resp.tool_calls]
        assert "search_restaurants" in called_names
        assert "view_cart" in called_names
        # Ensure no order was ever placed automatically.
        assert "place_order" not in called_names

    try:
        asyncio.run(_run())
    except GeminiUnavailableError as exc:
        pytest.skip(f"Live Gemini API unavailable ({exc.code}): {exc}")


@pytest.mark.asyncio
async def test_safe_ordering_sequence_and_isolation():
    """Verify add_to_cart -> preview_order -> explicit approval -> place_order."""
    test_mcp, svc, repo = _make_isolated_mcp()
    user_a = _make_isolated_user(diet="veg", city="Chennai", budget=1000.0)
    user_b = _make_isolated_user(diet="veg", city="Chennai", budget=1000.0)
    _, dish = _find_open_veg_dish(city="Chennai", max_price=400.0)
    cart_a = await svc.create_cart(user_a, dish["restaurant_id"])
    addr_id = 101
    repo.add_test_address(user_a, addr_id)

    with authenticated_user_context(user_a):
        cart_id = cart_a["id"]
        add_res = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart_id, "dish_id": dish["id"], "quantity": 1}
        )
        assert add_res.structured_content["ok"] is True

        preview_res = await test_mcp.call_tool("preview_order", {"cart_id": cart_id})
        preview_data = preview_res.structured_content
        assert preview_data["ok"] is True
        conf_id = preview_data["preview"]["confirmation_id"]
        assert conf_id

        # Cross-user isolation: User B cannot use User A's confirmation.
        with authenticated_user_context(user_b):
            cross_res = await test_mcp.call_tool(
                "place_order", {"cart_id": cart_id, "address_id": addr_id, "confirmation_id": conf_id}
            )
            assert cross_res.structured_content["ok"] is False

        # Missing/invalid confirmation rejected.
        bad_res = await test_mcp.call_tool(
            "place_order", {"cart_id": cart_id, "address_id": addr_id, "confirmation_id": "invalid-conf-id"}
        )
        assert bad_res.structured_content["ok"] is False

        # Valid confirmation places order in isolated MemoryRepository.
        place_res = await test_mcp.call_tool(
            "place_order", {"cart_id": cart_id, "address_id": addr_id, "confirmation_id": conf_id}
        )
        place_data = place_res.structured_content
        assert place_data["ok"] is True
        order_id = place_data["order"]["id"]

        # Reuse of same confirmation must fail.
        reuse_res = await test_mcp.call_tool(
            "place_order", {"cart_id": cart_id, "address_id": addr_id, "confirmation_id": conf_id}
        )
        assert reuse_res.structured_content["ok"] is False

        # Track order succeeds for owner.
        track_res = await test_mcp.call_tool("track_order", {"order_id": order_id})
        assert track_res.structured_content["ok"] is True


@pytest.mark.asyncio
async def test_cart_mutation_after_preview_invalidates_confirmation():
    """Mutating the cart after preview_order must reject the stale confirmation."""
    test_mcp, svc, repo = _make_isolated_mcp()
    user_id = _make_isolated_user(diet="veg", city="Chennai", budget=1500.0)
    _, dish = _find_open_veg_dish(city="Chennai", max_price=400.0)
    cart = await svc.create_cart(user_id, dish["restaurant_id"])
    addr_id = 102
    repo.add_test_address(user_id, addr_id)

    with authenticated_user_context(user_id):
        cart_id = cart["id"]
        add_res = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart_id, "dish_id": dish["id"], "quantity": 1}
        )
        assert add_res.structured_content["ok"] is True

        preview_res = await test_mcp.call_tool("preview_order", {"cart_id": cart_id})
        assert preview_res.structured_content["ok"] is True
        conf_id = preview_res.structured_content["preview"]["confirmation_id"]

        # Mutate cart after preview.
        add_res_2 = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart_id, "dish_id": dish["id"], "quantity": 1}
        )
        assert add_res_2.structured_content["ok"] is True

        # Old confirmation must now be rejected.
        place_res = await test_mcp.call_tool(
            "place_order", {"cart_id": cart_id, "address_id": addr_id, "confirmation_id": conf_id}
        )
        assert place_res.structured_content["ok"] is False


@pytest.mark.asyncio
async def test_allergen_rejection_on_add_to_cart():
    """Adding a dish containing a user's allergen must be rejected."""
    test_mcp, svc, _ = _make_isolated_mcp()
    dish = _find_dish_with_allergen("dairy")
    user_id = _make_isolated_user(diet="nonveg", allergens=["dairy"], city="Chennai", budget=2000.0)
    cart = await svc.create_cart(user_id, dish["restaurant_id"])

    with authenticated_user_context(user_id):
        res = await test_mcp.call_tool(
            "add_to_cart", {"cart_id": cart["id"], "dish_id": dish["id"], "quantity": 1}
        )
        assert res.structured_content["ok"] is False


def test_high_value_order_requires_separate_approval():
    """Orders above Rs. 2,000 require a second explicit high-value approval."""
    user_id = _make_isolated_user(diet="veg", city="Chennai", budget=5000.0)
    state = ConversationStore().get_or_create(None, user_id=user_id)
    state.pending_checkout = {
        "confirmation_id": "conf-high-value",
        "cart_fingerprint": "fp-123",
        "total": 2500.0,
    }
    state.approved_confirmation_id = "conf-high-value"
    state.approved_fingerprint = "fp-123"
    # No high_value_approved_confirmation_id yet -> must raise PolicyViolation.
    with pytest.raises(PolicyViolation):
        enforce_agent_tool_policy(
            "place_order",
            {"confirmation_id": "conf-high-value"},
            user_message="yes place the order",
            state=state,
        )
