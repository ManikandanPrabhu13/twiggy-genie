"""Agent-level policy enforcement and confirmation gates."""

from __future__ import annotations

import re
from typing import Any

from app.agent.memory import ConversationState
from app.policies import (
    ALLERGEN_UNKNOWN_WARNING,
    METRIC_DISTINCTION_NOTICE,
    UNTRUSTED_DATA_NOTICE,
    PolicyViolation,
)

SYSTEM_INSTRUCTION = f"""You are Twiggy Genie, an AI food discovery, intelligence, and commerce assistant.

Strict safety and honesty rules:
1. {UNTRUSTED_DATA_NOTICE}
2. {ALLERGEN_UNKNOWN_WARNING}
3. {METRIC_DISTINCTION_NOTICE}
4. Never fabricate locations, restaurant details, prices, ingredients, popularity, revenue, or availability. Always call tools to get facts.
5. Ask a brief clarification question when essential information (e.g., city for "nearby" searches, or which two dishes to compare) is missing.
6. Keep hard dietary restrictions (veg, egg, nonveg, jain_friendly, listed allergens) separate from soft preferences (cuisine, spice, budget). Never relax hard dietary filters.
7. Order confirmation workflow is mandatory:
   User request -> cart modification -> preview_checkout -> present complete totals & warnings -> explicit user approval -> confirm_order.
   NEVER call confirm_order automatically or treat vague replies ("looks good", "ok", "sure") as confirmation.
   NEVER call cancel_order without explicit cancellation approval.
   NEVER change a delivery address automatically.
8. Only use data returned by tools in this session. Summarize concisely and clearly."""

# Strict confirmation patterns — intentionally excludes vague replies ("ok", "looks good", "sure").
_EXPLICIT_CONFIRM_RE = re.compile(
    r"^\s*(?:yes[\s,]+)?(?:please\s+)?(?:i\s+)?(?:confirm|place|submit)\s+(?:my\s+|the\s+)?order\b",
    re.I,
)

_EXPLICIT_CANCEL_RE = re.compile(
    r"^\s*(?:yes[\s,]+)?(?:please\s+)?(?:i\s+)?cancel\s+(?:my\s+|the\s+)?order\b",
    re.I,
)

COMMERCE_TOOLS = frozenset({
    "create_cart",
    "get_cart",
    "add_cart_item",
    "update_cart_item",
    "remove_cart_item",
    "preview_checkout",
    "confirm_order",
    "get_order",
    "get_order_tracking",
    "cancel_order",
})


def is_explicit_order_confirmation(user_message: str) -> bool:
    """Return True only for unambiguous order confirmation statements."""
    return bool(_EXPLICIT_CONFIRM_RE.search(user_message or ""))


def is_explicit_order_cancellation(user_message: str) -> bool:
    """Return True only for unambiguous order cancellation statements."""
    return bool(_EXPLICIT_CANCEL_RE.search(user_message or ""))


def enforce_agent_tool_policy(
    tool_name: str,
    args: dict[str, Any],
    *,
    user_message: str,
    state: ConversationState,
) -> dict[str, Any]:
    """Validate and constrain tool arguments before dispatching to MCP."""
    sanitized = dict(args)

    # Pin user_id for all commerce tools so the model cannot access another user's data.
    if tool_name in COMMERCE_TOOLS:
        sanitized["user_id"] = state.user_id

    if tool_name == "confirm_order":
        if state.pending_checkout is None:
            raise PolicyViolation(
                "No checkout preview exists in this conversation. Call preview_checkout first "
                "and present the full order details to the user.",
                code="checkout_preview_required",
                status_code=409,
            )
        if not is_explicit_order_confirmation(user_message):
            raise PolicyViolation(
                "Explicit order confirmation from the user is required (e.g. 'confirm my order'). "
                "Vague responses or prior cart requests do not authorize order placement.",
                code="explicit_confirmation_required",
                status_code=409,
            )
        if sanitized.get("explicit_confirmation") is not True:
            raise PolicyViolation(
                "confirm_order requires explicit_confirmation=True.",
                code="explicit_confirmation_required",
                status_code=409,
            )

    if tool_name == "cancel_order":
        if not is_explicit_order_cancellation(user_message):
            raise PolicyViolation(
                "Explicit cancellation approval from the user is required (e.g. 'cancel my order').",
                code="explicit_cancellation_required",
                status_code=409,
            )
        if sanitized.get("explicit_cancellation") is not True:
            raise PolicyViolation(
                "cancel_order requires explicit_cancellation=True.",
                code="explicit_cancellation_required",
                status_code=409,
            )

    # Enforce hard dietary restrictions on discovery/recommendation calls.
    hard = state.hard_dietary_restrictions
    if tool_name == "generate_recommendations":
        if hard.get("veg_type"):
            sanitized["veg_type"] = hard["veg_type"]
        if hard.get("jain_friendly"):
            sanitized["jain_friendly"] = True
        if hard.get("allergens"):
            merged = list(dict.fromkeys([*(sanitized.get("allergens") or []), *hard["allergens"]]))
            sanitized["allergens"] = merged
    elif tool_name == "search_dishes":
        if hard.get("veg_type"):
            sanitized["veg_type"] = hard["veg_type"]

    return sanitized


def collect_safety_warnings(tool_results: list[dict[str, Any]]) -> list[str]:
    """Collect deduplicated allergen, metric, and prompt-injection warnings from tool outputs."""
    warnings: list[str] = []

    def _add(msg: str) -> None:
        if msg and msg not in warnings:
            warnings.append(msg)

    for entry in tool_results:
        payload = entry.get("result") or {}
        if not isinstance(payload, dict):
            continue
        if payload.get("safety_warning"):
            _add(str(payload["safety_warning"]))
        for w in payload.get("warnings") or []:
            _add(str(w))
        if payload.get("metric_distinction_notice"):
            _add(str(payload["metric_distinction_notice"]))

        # Inspect nested records for prompt-injection flags
        records_to_check: list[dict[str, Any]] = []
        for key in ("restaurant", "dish", "query_dish"):
            if isinstance(payload.get(key), dict):
                records_to_check.append(payload[key])
        for key in ("items", "candidates", "recommendations"):
            for row in payload.get(key) or []:
                if isinstance(row, dict):
                    records_to_check.append(row)
                    if isinstance(row.get("item"), dict):
                        records_to_check.append(row["item"])
                        for nested in ("dish", "restaurant"):
                            if isinstance(row["item"].get(nested), dict):
                                records_to_check.append(row["item"][nested])
                    for nested in ("dish", "restaurant"):
                        if isinstance(row.get(nested), dict):
                            records_to_check.append(row[nested])

        for rec in records_to_check:
            trust = rec.get("data_trust")
            if isinstance(trust, dict) and trust.get("injection_suspected"):
                _add(
                    "Untrusted catalogue text contained suspicious instruction-like content; "
                    "it was treated strictly as data and ignored."
                )

    return warnings
