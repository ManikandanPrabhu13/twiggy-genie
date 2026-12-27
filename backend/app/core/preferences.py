"""Unified User Preference Resolution Layer for Twiggy Genie.

Resolves effective request constraints with strict provenance and safety hierarchy:
1. Hard safety restrictions (diet, allergens): ALWAYS authoritative from the
   authenticated user's persisted profile. Message text or LLM arguments can
   never relax or override them.
2. Explicit current-message overrides: temporary, per-request overrides for soft
   preferences (city, budget, cuisine, spice level, delivery ETA, min rating).
   Never mutate the persisted profile.
3. Authenticated profile defaults: used when omitted from the current message.
4. Missing values: left unset (None) — never silently invented.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from app.core import database as db
from app.core.auth import UserProfile, eval_user_store
from app.core.persistence import SQLAlchemyUserProfileStore

PreferenceSource = Literal["current_message", "authenticated_profile", "system_default"]
ConstraintType = Literal["hard", "soft"]

KNOWN_CITIES: tuple[str, ...] = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
)

KNOWN_CUISINES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Biryani", re.compile(r"\bbir[iy]+ani\b", re.I)),
    ("Seafood", re.compile(r"\bseafood\b", re.I)),
    ("South Indian", re.compile(r"\bsouth\s+indian\b", re.I)),
    ("North Indian", re.compile(r"\bnorth\s+indian\b", re.I)),
    ("Mughlai", re.compile(r"\bmughlai\b", re.I)),
    ("Chinese", re.compile(r"\bchinese\b", re.I)),
    ("Italian", re.compile(r"\bitalian\b", re.I)),
)

_BUDGET_RE = re.compile(
    r"(?:under|below|max|less\s+than|within)\s*(?:₹|rs\.?|inr)?\s*([\d,]{2,7})",
    re.I,
)
_LOW_SPICE_RE = re.compile(r"\b(low\s+spice|mild|mildly\s+spicy|not\s+spicy|no\s+spice)\b", re.I)
_ETA_RE = re.compile(r"(?:under|within|below|max)\s+(\d{1,3})\s*(?:min|mins|minutes)\b", re.I)
_RATING_RE = re.compile(r"(?:rating\s*(?:>=|>|above|over|at\s+least)?|above|over)\s*([1-5](?:\.\d)?)\s*(?:stars?|\+)?", re.I)


@dataclass(frozen=True)
class ResolvedParam:
    value: Any
    source: PreferenceSource
    constraint_type: ConstraintType

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "source": self.source,
            "type": self.constraint_type,
        }


@dataclass
class ResolvedPreferences:
    diet: ResolvedParam
    allergens: ResolvedParam
    city: ResolvedParam
    budget: ResolvedParam
    cuisine: ResolvedParam
    max_spice: ResolvedParam
    max_eta_minutes: ResolvedParam
    min_rating: ResolvedParam
    extra: dict[str, Any] = field(default_factory=dict)

    def to_diagnostics_dict(self) -> dict[str, dict[str, Any]]:
        """Safe structured provenance dict (never includes tokens or PII)."""
        return {
            "diet": self.diet.to_dict(),
            "allergens": self.allergens.to_dict(),
            "city": self.city.to_dict(),
            "budget": self.budget.to_dict(),
            "cuisine": self.cuisine.to_dict(),
            "max_spice": self.max_spice.to_dict(),
            "max_eta_minutes": self.max_eta_minutes.to_dict(),
            "min_rating": self.min_rating.to_dict(),
        }

    def to_prompt_block(self) -> str:
        """Render concise authoritative preference context for Gemini."""
        lines = [
            f"- Hard diet ({self.diet.source}): {self.diet.value or 'none'}",
            f"- Hard allergens excluded ({self.allergens.source}): {self.allergens.value or []}",
        ]
        if self.city.value:
            lines.append(f"- Effective city ({self.city.source}): {self.city.value}")
        if self.budget.value is not None:
            lines.append(f"- Effective max_budget ({self.budget.source}): ₹{self.budget.value:g} (menu dish price filter)")
        if self.cuisine.value:
            lines.append(f"- Effective cuisine ({self.cuisine.source}): {self.cuisine.value}")
        if self.max_spice.value is not None:
            lines.append(f"- Effective max_spice ({self.max_spice.source}): {self.max_spice.value}")
        if self.max_eta_minutes.value is not None:
            lines.append(f"- Effective max_eta_minutes ({self.max_eta_minutes.source}): {self.max_eta_minutes.value}")
        if self.min_rating.value is not None:
            lines.append(f"- Effective min_rating ({self.min_rating.source}): {self.min_rating.value}")
        return "\n".join(lines)


def _extract_message_city(text: str) -> str | None:
    for city in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.I):
            return city
    return None


def _extract_message_budget(text: str) -> float | None:
    match = _BUDGET_RE.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    try:
        val = float(raw)
        return val if val >= 0 else None
    except ValueError:
        return None


def _extract_message_cuisine(text: str) -> str | None:
    for label, pattern in KNOWN_CUISINES:
        if pattern.search(text):
            return label
    return None


def _extract_message_eta(text: str) -> int | None:
    match = _ETA_RE.search(text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _extract_message_rating(text: str) -> float | None:
    match = _RATING_RE.search(text)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def resolve_preferences(
    *,
    profile: UserProfile | None,
    message: str = "",
) -> ResolvedPreferences:
    """Resolve effective request constraints without mutating ``profile``."""
    text = message or ""

    # A. Hard safety restrictions — strictly from authenticated persisted profile.
    diet_val = profile.diet if (profile and profile.diet) else None
    diet_src: PreferenceSource = "authenticated_profile" if diet_val else "system_default"
    allergen_val = list(profile.allergens) if (profile and profile.allergens) else []
    allergen_src: PreferenceSource = "authenticated_profile" if profile else "system_default"

    # B/C/D. Soft preferences — current_message overrides profile for this request only.
    msg_city = _extract_message_city(text)
    if msg_city is not None:
        city_param = ResolvedParam(msg_city, "current_message", "soft")
    elif profile and profile.city:
        city_param = ResolvedParam(profile.city, "authenticated_profile", "soft")
    else:
        city_param = ResolvedParam(None, "system_default", "soft")

    msg_budget = _extract_message_budget(text)
    if msg_budget is not None:
        budget_param = ResolvedParam(msg_budget, "current_message", "soft")
    elif profile and profile.budget and profile.budget > 0:
        budget_param = ResolvedParam(float(profile.budget), "authenticated_profile", "soft")
    else:
        budget_param = ResolvedParam(None, "system_default", "soft")

    msg_cuisine = _extract_message_cuisine(text)
    cuisine_param = (
        ResolvedParam(msg_cuisine, "current_message", "soft")
        if msg_cuisine is not None
        else ResolvedParam(None, "system_default", "soft")
    )

    spice_param = (
        ResolvedParam(1, "current_message", "soft")
        if _LOW_SPICE_RE.search(text)
        else ResolvedParam(None, "system_default", "soft")
    )

    msg_eta = _extract_message_eta(text)
    eta_param = (
        ResolvedParam(msg_eta, "current_message", "soft")
        if msg_eta is not None
        else ResolvedParam(None, "system_default", "soft")
    )

    msg_rating = _extract_message_rating(text)
    rating_param = (
        ResolvedParam(msg_rating, "current_message", "soft")
        if msg_rating is not None
        else ResolvedParam(None, "system_default", "soft")
    )

    return ResolvedPreferences(
        diet=ResolvedParam(diet_val, diet_src, "hard"),
        allergens=ResolvedParam(allergen_val, allergen_src, "hard"),
        city=city_param,
        budget=budget_param,
        cuisine=cuisine_param,
        max_spice=spice_param,
        max_eta_minutes=eta_param,
        min_rating=rating_param,
    )


async def load_authenticated_profile(user_id: int) -> UserProfile | None:
    """Load the authenticated user's persisted profile (PostgreSQL or dev fallback)."""
    if db._session_factory is not None:
        async with db._session_factory() as session:
            return await SQLAlchemyUserProfileStore(session).get(user_id)
    return eval_user_store.get(user_id)
