"""Idempotently load the checked-in restaurant and dish catalogue into PostgreSQL.

Run from the repository root with DATABASE_URL configured:
    python scripts/seed_database.py
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import create_engine, create_session_factory  # noqa: E402
from app.models import (  # noqa: E402
    Allergen, DataSource, Dish, DishAllergen, DishProvenance,
    Restaurant, RestaurantProvenance,
)
from app.core.config import settings  # noqa: E402


def load_rows(filename: str) -> list[dict]:
    return json.loads((ROOT / "dataset" / filename).read_text(encoding="utf-8"))


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")[:40]


async def seed() -> tuple[int, int, int]:
    """Upsert catalogue rows and add known allergen links without deleting data."""
    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL must be configured to run scripts/seed_database.py."
        )
    restaurants = load_rows("restaurants.json")
    dishes = load_rows("dishes.json")
    engine = create_engine(settings.database_url)
    sessions = create_session_factory(engine)
    restaurant_values = [
        {
            "id": row["id"], "name": row["name"], "city": row["city"],
            "cuisine": row["cuisine"], "description": row["description"],
            "latitude": row["lat"], "longitude": row["lng"],
            "rating": row["rating"], "open_hours": row["open_hours"],
            "is_open": row["is_open"], "price_band": row["price_band"],
        }
        for row in restaurants
    ]
    dish_values = [
        {key: row[key] for key in (
            "id", "restaurant_id", "name", "veg_type", "jain_friendly",
            "spice_level", "price", "prep_minutes", "rating",
        )}
        for row in dishes
    ]
    allergen_names = sorted({name for row in dishes for name in row["allergens"]})
    allergen_values = [{"id": slug(name), "name": name} for name in allergen_names]
    links = [
        {"dish_id": row["id"], "allergen_id": slug(name)}
        for row in dishes for name in row["allergens"]
    ]
    async with sessions() as session:
        async with session.begin():
            for model, rows, key in (
                (Restaurant, restaurant_values, "id"),
                (Dish, dish_values, "id"),
                (Allergen, allergen_values, "id"),
            ):
                if not rows:
                    continue
                statement = insert(model).values(rows)
                updates = {column: getattr(statement.excluded, column)
                           for column in rows[0] if column != key}
                await session.execute(
                    statement.on_conflict_do_update(index_elements=[getattr(model, key)], set_=updates)
                )
            if links:
                await session.execute(
                    insert(DishAllergen).values(links).on_conflict_do_nothing()
                )
            source_name = "Twiggy Genie synthetic catalogue v1"
            await session.execute(
                insert(DataSource)
                .values(
                    source_type="synthetic",
                    name=source_name,
                    description="Synthetic development catalogue from the checked-in dataset files.",
                )
                .on_conflict_do_nothing(index_elements=[DataSource.source_type, DataSource.name])
            )
            source = await session.scalar(
                select(DataSource).where(
                    DataSource.source_type == "synthetic",
                    DataSource.name == source_name,
                )
            )
            assert source is not None
            collected_at = datetime.now(timezone.utc)
            await session.execute(
                insert(RestaurantProvenance)
                .values([
                    {"restaurant_id": row["id"], "source_id": source.id,
                     "verification_status": "unverified", "collected_at": collected_at}
                    for row in restaurants
                ])
                .on_conflict_do_nothing()
            )
            await session.execute(
                insert(DishProvenance)
                .values([
                    {"dish_id": row["id"], "source_id": source.id,
                     "verification_status": "unverified", "collected_at": collected_at}
                    for row in dishes
                ])
                .on_conflict_do_nothing()
            )
    await engine.dispose()
    return len(restaurant_values), len(dish_values), len(links)


async def main() -> None:
    restaurants, dishes, links = await seed()
    print(f"Seeded catalogue: {restaurants} restaurants, {dishes} dishes, {links} known allergen links.")
    print("Synthetic provenance was recorded; missing allergen links mean unknown, not allergen-safe.")


if __name__ == "__main__":
    asyncio.run(main())
