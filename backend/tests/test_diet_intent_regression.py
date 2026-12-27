"""Regression tests for veg / non-veg dietary intent extraction."""

from __future__ import annotations

import pytest

from app.agent.intent import (
    _EXPLICIT_NONVEG_RE,
    _EXPLICIT_VEG_RE,
    build_context_prompt,
    extract_context_updates,
)
from app.agent.memory import ConversationState


@pytest.mark.parametrize(
    "phrase",
    [
        "non-vegetarian",
        "non vegetarian",
        "nonvegetarian",
        "non-veg",
        "non veg",
        "nonveg",
        "NON-VEGETARIAN",
        "Non-Vegetarian",
        "Non Vegetarian",
        "NON-VEG",
        "Non Veg",
        "NonVeg",
        "Find non-vegetarian restaurants in Bengaluru under ₹1,500. Show me the best options.",
        "Find non vegetarian restaurants in Chennai under ₹1,500.",
        "Best nonvegetarian biryani near Indiranagar.",
        "Show me non-veg options in Pune.",
        "Looking for non veg dinner.",
        "I prefer nonveg food.",
    ],
)
def test_nonveg_phrases_always_resolve_to_nonveg_and_never_trigger_veg(phrase: str):
    assert _EXPLICIT_NONVEG_RE.search(phrase) is not None
    assert _EXPLICIT_VEG_RE.search(phrase) is None

    state = ConversationState(conversation_id="conv-nonveg", user_id=1)
    extract_context_updates(phrase, state)
    assert state.hard_dietary_restrictions.get("veg_type") == "nonveg"

    ctx = build_context_prompt(state, {})
    assert "'veg_type': 'nonveg'" in ctx
    assert "'veg_type': 'veg'" not in ctx


@pytest.mark.parametrize(
    "phrase",
    [
        "veg",
        "vegetarian",
        "VEG",
        "Vegetarian",
        "Find vegetarian restaurants in Bengaluru under ₹1,500.",
        "Show me pure veg dishes in Chennai.",
    ],
)
def test_standalone_veg_phrases_resolve_to_veg(phrase: str):
    assert _EXPLICIT_NONVEG_RE.search(phrase) is None
    assert _EXPLICIT_VEG_RE.search(phrase) is not None

    state = ConversationState(conversation_id="conv-veg", user_id=2)
    extract_context_updates(phrase, state)
    assert state.hard_dietary_restrictions.get("veg_type") == "veg"


def test_explicit_nonveg_does_not_overwrite_itself_with_veg():
    state = ConversationState(conversation_id="conv-switch", user_id=3)
    extract_context_updates("Find non-vegetarian restaurants in Bengaluru.", state)
    assert state.hard_dietary_restrictions.get("veg_type") == "nonveg"

    # Follow-up mentioning non-veg again must keep veg_type == "nonveg".
    extract_context_updates("Show me the best non-vegetarian dishes.", state)
    assert state.hard_dietary_restrictions.get("veg_type") == "nonveg"
