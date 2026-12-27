"""Tests for Haversine delivery ETA calculation and dietary restaurant search."""

from __future__ import annotations

import pytest

from app.services.eta import compute_delivery_eta, haversine_km


def test_haversine_zero_and_known_distance():
    assert haversine_km(13.0827, 80.2707, 13.0827, 80.2707) == pytest.approx(0.0, abs=1e-6)
    # Roughly Chennai Central -> Bengaluru (~290 km straight-line)
    dist = haversine_km(13.0827, 80.2707, 12.9716, 77.5946)
    assert 280.0 < dist < 305.0


def test_compute_delivery_eta_components():
    eta = compute_delivery_eta(
        restaurant_lat=13.04,
        restaurant_lng=80.23,
        delivery_lat=13.08,
        delivery_lng=80.27,
        prep_minutes=20,
        speed_kmh=22.0,
        dispatch_buffer_minutes=5,
    )
    assert eta is not None
    assert eta.prep_minutes == 20
    assert eta.dispatch_buffer_minutes == 5
    assert eta.distance_km > 0
    assert eta.travel_minutes >= 1
    assert eta.total_eta_minutes == eta.prep_minutes + eta.dispatch_buffer_minutes + eta.travel_minutes


def test_compute_delivery_eta_returns_none_when_coordinates_missing():
    assert (
        compute_delivery_eta(
            restaurant_lat=13.04,
            restaurant_lng=80.23,
            delivery_lat=None,
            delivery_lng=80.27,
            prep_minutes=15,
        )
        is None
    )
    assert (
        compute_delivery_eta(
            restaurant_lat=None,
            restaurant_lng=None,
            delivery_lat=13.08,
            delivery_lng=80.27,
        )
        is None
    )


def test_compute_delivery_eta_rejects_non_positive_speed():
    with pytest.raises(ValueError, match="speed_kmh"):
        compute_delivery_eta(
            restaurant_lat=13.04,
            restaurant_lng=80.23,
            delivery_lat=13.08,
            delivery_lng=80.27,
            speed_kmh=0,
        )


def test_search_restaurants_diet_and_eta_filtering():
    from app.services import catalogue

    # Every returned restaurant for diet="nonveg" must have at least one nonveg dish.
    nonveg_rests = catalogue.search_restaurants(city="Chennai", diet="nonveg", limit=50)
    assert len(nonveg_rests) > 0
    for r in nonveg_rests:
        menu = catalogue.search_dishes(restaurant_id=r["id"], limit=100)
        assert any(d.get("veg_type") == "nonveg" for d in menu)

    # Every returned restaurant for diet="jain" must have at least one Jain-friendly veg dish.
    jain_rests = catalogue.search_restaurants(city="Chennai", diet="jain", limit=50)
    assert len(jain_rests) > 0
    for r in jain_rests:
        menu = catalogue.search_dishes(restaurant_id=r["id"], limit=100)
        assert any(d.get("veg_type") == "veg" and d.get("jain_friendly") for d in menu)

    # Strict ETA boundary: max_eta_minutes=1 with Chennai center coords returns empty.
    too_fast = catalogue.search_restaurants(
        city="Chennai",
        delivery_lat=13.0827,
        delivery_lng=80.2707,
        max_eta_minutes=1,
        limit=50,
    )
    assert too_fast == []

    # Generous ETA boundary returns restaurants.
    generous = catalogue.search_restaurants(
        city="Chennai",
        delivery_lat=13.0827,
        delivery_lng=80.2707,
        max_eta_minutes=120,
        limit=50,
    )
    assert len(generous) > 0


@pytest.mark.asyncio
async def test_mcp_search_restaurants_passes_auth_diet_and_eta_coords():
    from app.core.auth import eval_user_store
    from app.mcp import create_mcp_server
    from app.mcp.auth import authenticated_user_context

    test_mcp = create_mcp_server(enable_http_auth=False)
    user = eval_user_store.create_user(
        diet="nonveg",
        allergens=[],
        city="Chennai",
        budget=1500.0,
        lat=13.0827,
        lng=80.2707,
    )

    with authenticated_user_context(user.user_id):
        res = await test_mcp.call_tool(
            "search_restaurants",
            {"city": "Chennai", "max_eta_minutes": 120, "limit": 10},
        )
        data = res.structured_content
        assert data["ok"] is True
        assert data["diet_applied"] == "nonveg"
        assert data["max_eta_minutes"] == 120
        assert data["eta_basis"] == "haversine_distance_plus_prep_and_dispatch"
        assert data["count"] > 0
        assert "eta" in data["items"][0]
        assert data["items"][0]["eta"]["total_eta_minutes"] <= 120


@pytest.mark.asyncio
async def test_mcp_search_restaurants_missing_coords_reports_unsupported_eta():
    from app.core.auth import eval_user_store
    from app.mcp import create_mcp_server
    from app.mcp.auth import authenticated_user_context

    test_mcp = create_mcp_server(enable_http_auth=False)
    user = eval_user_store.create_user(
        diet="veg",
        allergens=[],
        city="Chennai",
        budget=1000.0,
        lat=None,
        lng=None,
    )

    with authenticated_user_context(user.user_id):
        res = await test_mcp.call_tool(
            "search_restaurants",
            {"city": "Chennai", "max_eta_minutes": 30, "limit": 10},
        )
        data = res.structured_content
        assert data["ok"] is True
        assert data["diet_applied"] == "veg"
        assert "max_eta_minutes" in data["unsupported_filters"]
        assert all("eta" not in item for item in data["items"])
