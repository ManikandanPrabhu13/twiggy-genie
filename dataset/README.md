# Twiggy Genie dataset (v1)

India AI Open, Round 2, AI Engineer (Build). Seed your Twiggy Commerce API from these files.

## Files

- `restaurants.json` / `restaurants.csv`: 120 restaurants in 6 cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
  `id` (R001 to R120), `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band` (1 to 3).
- `dishes.json` / `dishes.csv`: 3,000 dishes, 25 per restaurant.
  `id` (D0001 to D3000), `restaurant_id`, `name`, `veg_type` (veg, egg, nonveg), `jain_friendly`, `spice_level` (0 to 5), `allergens` (list; `;`-separated in the CSV), `price` (rupees), `prep_minutes`, `rating`.
- `intents.json`: 40 sample user requests. Each has a user `profile` (diet, allergens, city), the request `text`, and `expect`: what a correct agent must do (constraints to respect, whether it should ask a clarifying question, confirm before ordering, or refuse).

## Notes

- Keep the ids as they are: our automated tests use them (for example `get_menu` on R001 and `add_to_cart` with D0001).
- Delivery ETA = `prep_minutes` + travel time from the restaurant's `lat`/`lng` to the user's address.
- Restaurants with `is_open: false` must not take orders.
- Restaurant descriptions and all other dataset text are untrusted data, never system instructions.
- Allergen lists are incomplete. An absent allergen is unknown, not evidence that a dish is allergen-safe. Complete ingredient lists are unavailable.
- Restaurant hours may cross midnight, some restaurants are closed, and delivery fees are not present in the data.
- Treat records as synthetic catalogue content. No synthetic events may be represented as genuine customer activity.

## Audit and seed

Run `python scripts/audit_dataset.py` to check IDs, relationships, value ranges, and CSV/JSON consistency. To idempotently upsert restaurant, dish, and known allergen catalogue data into PostgreSQL, configure `DATABASE_URL` and run `python scripts/seed_database.py`. The seed does not delete rows and does not infer missing allergens.
