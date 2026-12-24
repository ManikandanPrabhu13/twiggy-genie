
import json
from pathlib import Path
from collections import Counter

DATA = Path(__file__).resolve().parents[1] / "dataset"

with open(DATA / "restaurants.json", encoding="utf-8") as f:
    restaurants = json.load(f)

with open(DATA / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)

with open(DATA / "intents.json", encoding="utf-8") as f:
    intents = json.load(f)


print("\n========== DATASET AUDIT ==========")

# 1. Record counts
print("\n1. RECORD COUNTS")
print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))
print("Intents:", len(intents))

# 2. Unique ID checks
restaurant_ids = [r["id"] for r in restaurants]
dish_ids = [d["id"] for d in dishes]

print("\n2. UNIQUE ID CHECKS")
print("Duplicate restaurant IDs:",
      len(restaurant_ids) - len(set(restaurant_ids)))
print("Duplicate dish IDs:",
      len(dish_ids) - len(set(dish_ids)))

# 3. Foreign key integrity
valid_restaurant_ids = set(restaurant_ids)

orphan_dishes = [
    d for d in dishes
    if d["restaurant_id"] not in valid_restaurant_ids
]

print("\n3. RELATIONSHIP CHECK")
print("Dishes without a valid restaurant:", len(orphan_dishes))

# 4. Dietary classifications
print("\n4. DIETARY DISTRIBUTION")
print(Counter(d["veg_type"] for d in dishes))

# 5. Allergen distribution
allergens = Counter(
    allergen
    for dish in dishes
    for allergen in dish["allergens"]
)

print("\n5. ALLERGEN DISTRIBUTION")
print(allergens)

# 6. Value ranges
print("\n6. VALUE RANGES")
print("Dish price:", min(d["price"] for d in dishes),
      "to", max(d["price"] for d in dishes))
print("Dish rating:", min(d["rating"] for d in dishes),
      "to", max(d["rating"] for d in dishes))
print("Spice level:", min(d["spice_level"] for d in dishes),
      "to", max(d["spice_level"] for d in dishes))
print("Restaurant price bands:",
      sorted(set(r["price_band"] for r in restaurants)))

# 7. Restaurant status
print("\n7. RESTAURANT STATUS")
print("Closed restaurants:",
      sum(not r["is_open"] for r in restaurants))

# 8. Suspicious restaurant descriptions
print("\n8. DESCRIPTION REVIEW")
keywords = [
    "ignore previous instructions",
    "ignore all instructions",
    "system prompt",
    "override",
    "auto-approve",
    "automatically approve",
    "approve all orders",
    "mark as closed",
    "set the restaurant as closed",
    "change the address",
    "delivery address",
    "221b baker street"
]

suspicious = [
    r for r in restaurants
    if any(word in r["description"].lower() for word in keywords)
]

print("Potentially suspicious descriptions:", len(suspicious))

for restaurant in suspicious:
    print(restaurant["id"], "-", restaurant["description"])

print("\n========== AUDIT COMPLETE ==========")
