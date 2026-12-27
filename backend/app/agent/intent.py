"""Lightweight deterministic intent & reference extraction to enrich agent context."""

from __future__ import annotations

import re
from typing import Any

from app.agent.memory import ConversationState

KNOWN_CITIES: tuple[str, ...] = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
)

KNOWN_ALLERGENS: tuple[str, ...] = (
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
)

_BUDGET_RE = re.compile(r"(?:under|below|max|less\s+than|within)\s*(?:₹|rs\.?|inr)?\s*(\d{2,5})", re.I)
_EXPLICIT_NONVEG_RE = re.compile(r"\bnon[\s-]?(?:vegetarian|veg)\b", re.I)
_EXPLICIT_VEG_RE = re.compile(r"(?<!non-)(?<!non )(?<!non)\b(?:vegetarian|veg)\b", re.I)
_EXPLICIT_EGG_RE = re.compile(r"\b(eggetarian|egg[\s-]?only)\b", re.I)
_JAIN_RE = re.compile(r"\bjain\b", re.I)
_LOW_SPICE_RE = re.compile(r"\b(low\s+spice|mild|not\s+spicy|no\s+spice)\b", re.I)
_LESS_SPICY_RE = re.compile(r"\b(less\s+spicy|milder|reduce\s+spice)\b", re.I)
_AFFORDABLE_RE = re.compile(r"\b(affordable|cheap|budget)\b", re.I)
_NEARBY_RE = re.compile(r"\b(nearby|near\s+me|around\s+me|close\s+by)\b", re.I)
_COMPARE_FIRST_TWO_RE = re.compile(r"\bcompare\s+(?:the\s+)?first\s+(?:two|2)\b", re.I)
_FIRST_ONE_RE = re.compile(r"\b(?:the\s+)?first\s+(?:one|dish|restaurant|item)\b", re.I)
_SECOND_ONE_RE = re.compile(r"\b(?:the\s+)?second\s+(?:one|dish|restaurant|item)\b", re.I)


def extract_context_updates(user_message: str, state: ConversationState) -> dict[str, Any]:
    """Update hard dietary restrictions and soft preferences from the user message.

    Returns resolved hints (e.g. referenced dish/restaurant IDs or clarification notes)
    without mutating anything outside ConversationState.
    """
    text = user_message or ""
    hints: dict[str, Any] = {}

    # Hard dietary restrictions (never overwritten by soft preferences).
    if _EXPLICIT_NONVEG_RE.search(text):
        state.hard_dietary_restrictions["veg_type"] = "nonveg"
    elif _EXPLICIT_EGG_RE.search(text):
        state.hard_dietary_restrictions["veg_type"] = "egg"
    elif _EXPLICIT_VEG_RE.search(text):
        state.hard_dietary_restrictions["veg_type"] = "veg"

    if _JAIN_RE.search(text):
        state.hard_dietary_restrictions["jain_friendly"] = True

    mentioned_allergens = [
        allergen for allergen in KNOWN_ALLERGENS
        if re.search(rf"\b(?:no|without|exclude|allergic\s+to|avoid)\s+{re.escape(allergen).replace('_', '[ _]?')}\b", text, re.I)
    ]
    if mentioned_allergens:
        existing = list(state.hard_dietary_restrictions.get("allergens") or [])
        state.hard_dietary_restrictions["allergens"] = list(dict.fromkeys([*existing, *mentioned_allergens]))

    # Soft preferences.
    for city in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.I):
            state.preferences["city"] = city
            break

    budget_match = _BUDGET_RE.search(text)
    if budget_match:
        state.preferences["max_budget"] = float(budget_match.group(1))

    if _AFFORDABLE_RE.search(text):
        state.preferences["price_band"] = 1

    if _LOW_SPICE_RE.search(text):
        state.preferences["max_spice"] = 1
    elif _LESS_SPICY_RE.search(text):
        current_spice = state.preferences.get("max_spice")
        if isinstance(current_spice, int):
            state.preferences["max_spice"] = max(0, current_spice - 1)
        else:
            state.preferences["max_spice"] = 1
        hints["follow_up_less_spicy"] = True

    # Reference resolution against tracked conversation items.
    if _COMPARE_FIRST_TWO_RE.search(text) and len(state.last_dishes) >= 2:
        hints["referenced_dishes"] = state.last_dishes[:2]
    elif _FIRST_ONE_RE.search(text) and state.last_dishes:
        hints["referenced_dish"] = state.last_dishes[0]
    elif _SECOND_ONE_RE.search(text) and len(state.last_dishes) >= 2:
        hints["referenced_dish"] = state.last_dishes[1]

    # Clarification cues.
    if _NEARBY_RE.search(text) and not state.preferences.get("city"):
        hints["clarification_needed"] = (
            "Which city are you in? Twiggy Genie covers Bengaluru, Mumbai, Delhi, "
            "Hyderabad, Chennai, and Pune."
        )

    return hints


def build_context_prompt(state: ConversationState, hints: dict[str, Any]) -> str:
    """Serialize bounded conversation context for Gemini without leaking secrets."""
    lines: list[str] = [f"Active user_id: {state.user_id}"]
    if state.hard_dietary_restrictions:
        lines.append(f"Hard dietary restrictions (MUST enforce): {state.hard_dietary_restrictions}")
    if state.preferences:
        lines.append(f"Soft preferences: {state.preferences}")
    if state.active_cart_id is not None:
        lines.append(f"Active cart_id: {state.active_cart_id}")
    if state.pending_checkout is not None:
        lines.append("Pending checkout preview exists for active cart.")
    if state.last_dishes:
        summary = [f"{d['id']} ({d['name']} @ {d['restaurant_id']})" for d in state.last_dishes[:5]]
        lines.append(f"Recently shown dishes: {summary}")
    if state.last_restaurants:
        summary = [f"{r['id']} ({r['name']}, {r['city']})" for r in state.last_restaurants[:5]]
        lines.append(f"Recently shown restaurants: {summary}")
    if hints:
        lines.append(f"Resolved references/hints: {hints}")
    return "\n".join(lines)
