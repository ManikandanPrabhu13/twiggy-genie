from pathlib import Path
import sys

from scripts.audit_dataset import audit_dataset
import pytest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


def test_checked_in_dataset_passes_audit() -> None:
    assert audit_dataset(ROOT / "dataset") == []


def test_dataset_audit_detects_csv_json_drift(tmp_path: Path) -> None:
    import json
    import shutil

    dataset = tmp_path / "dataset"
    shutil.copytree(ROOT / "dataset", dataset)
    rows = json.loads((dataset / "restaurants.json").read_text(encoding="utf-8"))
    rows[0]["name"] = "Changed value"
    (dataset / "restaurants.json").write_text(json.dumps(rows), encoding="utf-8")

    errors = audit_dataset(dataset)
    assert any("CSV/JSON value differs" in error for error in errors)


def test_metadata_covers_platform_foundation() -> None:
    from app.models import Base

    expected = {
        "users", "user_food_profiles", "user_allergies",
        "user_dietary_restrictions", "user_food_preferences",
        "user_avoided_ingredients", "restaurants", "dishes",
        "allergens", "dish_allergens", "dish_categories",
        "dish_category_mappings", "dish_equivalence_groups",
        "dish_equivalence_members", "dish_ratings", "data_sources",
        "restaurant_provenance", "dish_provenance", "food_events",
        "dish_stats_daily", "carts", "cart_items", "orders",
        "order_items", "order_status_history", "order_confirmations",
    }
    assert expected <= set(Base.metadata.tables)
    for table in Base.metadata.tables.values():
        for foreign_key in table.foreign_keys:
            assert foreign_key.column.table.name in Base.metadata.tables


def test_popularity_and_satisfaction_are_separate() -> None:
    from app.models import Base

    daily = Base.metadata.tables["dish_stats_daily"].c
    assert {"orders_completed", "ratings_count", "average_rating"} <= set(daily.keys())
    assert "rating" in Base.metadata.tables["dish_ratings"].c


@pytest.mark.asyncio
async def test_catalogue_api_search_and_menu() -> None:
    import httpx
    from app.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/restaurants", params={"city": "Pune", "limit": 5})
        assert response.status_code == 200
        assert len(response.json()["items"]) == 5
        assert response.json()["source"] == "synthetic_dataset"
        menu = await client.get("/api/restaurants/R001/menu", params={"limit": 3})
        assert menu.status_code == 200
        assert len(menu.json()["items"]) == 3


@pytest.mark.asyncio
async def test_dish_filters_and_readiness_without_database() -> None:
    import httpx
    from app.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/dishes", params={"veg_type": "veg", "max_spice": 0, "limit": 10})
        assert response.status_code == 200
        assert all(row["veg_type"] == "veg" and row["spice_level"] == 0 for row in response.json()["items"])
        assert (await client.get("/ready")).json()["database"] == "not_configured"
