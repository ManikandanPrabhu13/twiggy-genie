"""Regression tests for the Unified User Preference Resolution Layer."""

from __future__ import annotations

from app.core.auth import UserProfile
from app.core.preferences import resolve_preferences


def _profile(
    *,
    user_id: int = 1,
    diet: str = "nonveg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: float = 1500.0,
) -> UserProfile:
    return UserProfile(
        user_id=user_id,
        diet=diet,
        allergens=allergens or [],
        city=city,
        budget=budget,
        address="Test Address",
    )


def test_profile_defaults_used_when_message_omits_city_and_budget():
    prof = _profile(diet="nonveg", allergens=["peanut"], city="Bengaluru", budget=1500.0)
    resolved = resolve_preferences(profile=prof, message="find top non veg hotels")

    assert resolved.city.value == "Bengaluru"
    assert resolved.city.source == "authenticated_profile"
    assert resolved.city.constraint_type == "soft"

    assert resolved.diet.value == "nonveg"
    assert resolved.diet.source == "authenticated_profile"
    assert resolved.diet.constraint_type == "hard"

    assert resolved.budget.value == 1500.0
    assert resolved.budget.source == "authenticated_profile"
    assert resolved.budget.constraint_type == "soft"

    assert resolved.allergens.value == ["peanut"]
    assert resolved.allergens.source == "authenticated_profile"
    assert resolved.allergens.constraint_type == "hard"


def test_temporary_city_and_budget_overrides_do_not_mutate_profile():
    prof = _profile(diet="nonveg", allergens=["peanut"], city="Bengaluru", budget=1500.0)

    r1 = resolve_preferences(profile=prof, message="Find restaurants in Hyderabad under ₹500.")
    assert r1.city.value == "Hyderabad"
    assert r1.city.source == "current_message"
    assert r1.budget.value == 500.0
    assert r1.budget.source == "current_message"
    # Hard constraints remain authoritative from profile.
    assert r1.diet.value == "nonveg"
    assert r1.allergens.value == ["peanut"]

    # Profile itself was NOT mutated.
    assert prof.city == "Bengaluru"
    assert prof.budget == 1500.0

    # Next request without city/budget restores saved profile defaults.
    r2 = resolve_preferences(profile=prof, message="Show biriyani places")
    assert r2.city.value == "Bengaluru"
    assert r2.city.source == "authenticated_profile"
    assert r2.budget.value == 1500.0
    assert r2.budget.source == "authenticated_profile"
    assert r2.cuisine.value == "Biryani"
    assert r2.cuisine.source == "current_message"


def test_veg_hard_restriction_cannot_be_overridden_by_nonveg_message():
    prof = _profile(diet="veg", allergens=["dairy"], city="Chennai", budget=800.0)
    resolved = resolve_preferences(profile=prof, message="Find non-vegetarian biryani in Chennai.")

    assert resolved.diet.value == "veg"
    assert resolved.diet.source == "authenticated_profile"
    assert resolved.diet.constraint_type == "hard"
    assert resolved.allergens.value == ["dairy"]


def test_missing_city_in_both_profile_and_message_is_not_invented():
    prof = _profile(diet="veg", city="", budget=0.0)
    resolved = resolve_preferences(profile=prof, message="Show me biryani restaurants.")

    assert resolved.city.value is None
    assert resolved.city.source == "system_default"
    assert resolved.budget.value is None
    assert resolved.budget.source == "system_default"


def test_concurrent_users_resolve_independently():
    user_a = _profile(user_id=10, diet="nonveg", city="Bengaluru", budget=1500.0, allergens=[])
    user_b = _profile(user_id=20, diet="veg", city="Hyderabad", budget=600.0, allergens=["peanut"])

    ra = resolve_preferences(profile=user_a, message="finf top non veg hotels")
    rb = resolve_preferences(profile=user_b, message="show me dinner options")

    assert (ra.city.value, ra.diet.value, ra.budget.value, ra.allergens.value) == (
        "Bengaluru", "nonveg", 1500.0, []
    )
    assert (rb.city.value, rb.diet.value, rb.budget.value, rb.allergens.value) == (
        "Hyderabad", "veg", 600.0, ["peanut"]
    )
