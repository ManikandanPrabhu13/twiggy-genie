import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app
from app.schemas.intelligence import RecommendationRequest
from app.services import intelligence


def test_restaurant_ranking_is_rating_sorted_and_stable() -> None:
    first = intelligence.rank_restaurants(city="Pune", limit=8)
    assert first == intelligence.rank_restaurants(city="Pune", limit=8)
    assert [x["score"] for x in first] == sorted((x["score"] for x in first), reverse=True)


def test_dish_rating_price_and_value_are_explained() -> None:
    rows = intelligence.top_dishes("R001", limit=5)
    assert len(rows) == 5
    assert [x["score"] for x in rows] == sorted((x["score"] for x in rows), reverse=True)
    comparison = intelligence.compare_dish("D0001")
    assert comparison is not None
    assert "revenue" in comparison["unavailable_metrics"]
    assert all(0 <= x["confidence"] <= 1 for x in comparison["candidates"])


def test_recommendation_hard_filters_and_unknown_safety() -> None:
    result = intelligence.recommend(RecommendationRequest(
        veg_type="veg", max_budget=500, max_spice=0, jain_friendly=True,
        allergens=["dairy"], cuisines=["South Indian"], limit=20,
    ))
    for rec in result["recommendations"]:
        dish = rec["item"]["dish"]
        assert dish["veg_type"] == "veg" and dish["spice_level"] == 0
        assert dish["jain_friendly"] and dish["price"] <= 500
        assert "not certified safe" in " ".join(result["warnings"])
        assert rec["allergen_status"] in {"unknown_or_incomplete", "listed_allergens_checked"}
    assert any("Ingredient lists are unavailable" in w for w in result["warnings"])


@pytest.mark.asyncio
async def test_intelligence_endpoints() -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        ranking = await client.get("/api/intelligence/restaurants/rankings", params={"city": "Pune"})
        assert ranking.status_code == 200 and ranking.json()["items"]
        top = await client.get("/api/restaurants/R001/top-dishes")
        assert top.status_code == 200 and top.json()["metric"] == "catalogue_rating"
        comparison = await client.get("/api/intelligence/dishes/D0001/compare")
        assert comparison.status_code == 200
        comp_body = comparison.json()
        assert comp_body["source"] == "synthetic_dataset"
        assert comp_body["candidates"]
        first_candidate = comp_body["candidates"][0]
        assert {"value_score", "value_formula", "comparison"} <= set(first_candidate.keys())
        recommendation = await client.post("/api/recommendations", json={"veg_type": "veg", "limit": 3})
        assert recommendation.status_code == 200
        recs = recommendation.json()["recommendations"]
        assert len(recs) == 3
        assert "allergen_status" in recs[0] and recs[0]["allergen_status"] is not None
        assert "preference_matches" in recs[0]


@pytest.mark.asyncio
async def test_cors_middleware_allows_configured_origin() -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.options(
            "/api/restaurants",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


@pytest.mark.asyncio
async def test_discovery_errors_and_empty_results() -> None:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/api/restaurants/not-real")).status_code == 404
        assert (await client.get("/api/dishes/not-real")).status_code == 404
        assert (await client.get("/api/restaurants", params={"city": "Atlantis"})).json()["items"] == []
        assert (await client.get("/api/dishes", params={"q": "not a real dish"})).json()["items"] == []
        assert (await client.get("/api/restaurants", params={"limit": 101})).status_code == 422
