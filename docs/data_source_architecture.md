# Data-Source Architecture — Twiggy Genie

## Current Coexistence Model

Twiggy Genie currently runs with **two distinct data paths** sharing the same canonical catalogue IDs (`R001`–`R120`, `D0001`–`D3000`):

| Layer | Source of Truth | Backing Store | Behavior when `DATABASE_URL` is unset |
|---|---|---|---|
| Discovery (`/api/restaurants*`, `/api/dishes*`) | Checked-in JSON (`dataset/restaurants.json`, `dataset/dishes.json`) | In-memory at process startup (`app/services/catalogue.py`) | Fully available (`source: "synthetic_dataset"`) |
| Food Intelligence (`/api/intelligence/*`, `/api/recommendations`) | Checked-in JSON via `catalogue.py` | In-memory | Fully available (`source: "synthetic_dataset"`) |
| Commerce (`/api/carts*`, `/api/orders*`) | PostgreSQL (`SQLAlchemyRepository`) | PostgreSQL via SQLAlchemy async (`asyncpg`) | Returns `503 Service Unavailable` (no silent memory fallback) |
| Pricing & availability validation during commerce | Checked-in JSON via `catalogue.py` | In-memory | Validates dish/restaurant existence and `is_open` before writing to PostgreSQL |

## Shared Contracts & Guarantees

- **Preserved IDs**: `restaurants.id` (`R001`–`R120`) and `dishes.id` (`D0001`–`D3000`) are identical in JSON, CSV, and PostgreSQL (`scripts/seed_database.py`).
- **Provenance**: Seeded PostgreSQL rows record `synthetic` provenance in `data_sources`, `restaurant_provenance`, and `dish_provenance`.
- **Allergen honesty**: Missing allergen entries represent *unknown*, never allergen-safe, across both JSON intelligence and PostgreSQL `dish_allergens`.
- **Price snapshotting**: `cart_items.unit_price` and `order_items.unit_price`/`item_total` snapshot prices at write time so historical orders remain immutable even if catalogue prices later change.

## Known Trade-offs / Divergence Risks

1. **Dual source of truth**: If a restaurant's `is_open` flag or dish `price` changes in PostgreSQL without updating `dataset/*.json`, discovery/intelligence and `CommerceService._valid_dish()` will observe stale JSON values while DB foreign keys enforce PostgreSQL rows.
2. **Catalogue ID drift**: Commerce fails with a PostgreSQL foreign-key error if `scripts/seed_database.py` has not been run on the target database before creating carts/orders.
3. **Seed upsert behavior**: `scripts/seed_database.py` uses `ON CONFLICT DO UPDATE` for `restaurants`, `dishes`, and `allergens`, so re-running it is duplicate-free but will overwrite manual edits to those seeded columns.

## Planned Unification Path (Post-Phase 2)

Once live PostgreSQL verification passes:
1. Introduce a `CatalogueRepository` protocol mirroring `commerce.Repository`, backed by PostgreSQL when configured (with JSON retained strictly for seeding, dataset audits, and offline unit tests).
2. Read `is_open` and authoritative `price` from PostgreSQL inside the checkout/confirmation transaction to eliminate JSON↔DB pricing drift.
3. Keep `synthetic_dataset` provenance labels until real external data sources are integrated.
