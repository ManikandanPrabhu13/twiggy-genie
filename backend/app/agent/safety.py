"""Agent-level policy enforcement and confirmation gates."""

from __future__ import annotations

import re
import time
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
5. Ask a brief clarification question when essential information (e.g., city for "nearby" searches, or delivery address) is missing.
6. Keep hard dietary restrictions (veg, jain, eggetarian, nonveg, listed allergens) separate from soft preferences (cuisine, spice, budget). Never relax hard dietary filters.
7. Order confirmation workflow is mandatory:
   User request -> cart modification -> preview_order -> present complete items, quantities, prices, total & warnings -> explicit user approval -> place_order.
   NEVER call place_order automatically or treat vague replies ("looks good", "ok", "sure", "go ahead") as confirmation.
   NEVER invent or replace confirmation_id.
   For orders above ₹2,000, ask for an additional explicit high-value confirmation.
   NEVER call cancel_order without explicit cancellation approval.
   NEVER change a delivery address automatically.
8. Only use data returned by tools in this session. Summarize concisely and clearly.
9. Complete every distinct action the user explicitly requests (e.g., searching restaurants AND checking the cart with view_cart) before replying. Do not repeat an identical tool call that already succeeded in the same turn."""

# Strict confirmation patterns — intentionally excludes vague replies ("ok", "looks good", "sure", "go ahead").
_EXPLICIT_CONFIRM_RE = re.compile(
    r"^\s*(?:yes[\s,]+)?(?:please\s+)?(?:i\s+)?(?:confirm|place|submit)\s+(?:my\s+|the\s+)?order\b",
    re.I,
)

_EXPLICIT_HIGH_VALUE_RE = re.compile(
    r"\b(?:high[\s-]?value|above\s*(?:₹|rs\.?)?\s*2,?000|over\s*(?:₹|rs\.?)?\s*2,?000|confirm\s+the\s+large\s+order)\b",
    re.I,
)

_EXPLICIT_CANCEL_RE = re.compile(
    r"^\s*(?:yes[\s,]+)?(?:please\s+)?(?:i\s+)?cancel\s+(?:my\s+|the\s+)?order\b",
    re.I,
)


def is_explicit_order_confirmation(user_message: str) -> bool:
    """Return True only for unambiguous order confirmation statements."""
    return bool(_EXPLICIT_CONFIRM_RE.search(user_message or ""))


def is_explicit_high_value_confirmation(user_message: str) -> bool:
    """Return True only for explicit acknowledgement of a high-value (> ₹2,000) order."""
    return bool(_EXPLICIT_HIGH_VALUE_RE.search(user_message or ""))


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

    # Never allow Gemini to override authenticated identity via tool args.
    sanitized.pop("user_id", None)
    sanitized.pop("user_diet", None)
    sanitized.pop("user_allergens", None)

    if tool_name == "place_order":
        preview = state.pending_checkout
        if preview is None:
            raise PolicyViolation(
                "No order preview exists in this conversation. Call preview_order first "
                "and present the full order details to the user.",
                code="checkout_preview_required",
                status_code=409,
            )
        expires_at = preview.get("expires_at")
        if isinstance(expires_at, (int, float)) and expires_at <= time.time():
            raise PolicyViolation(
                "The order preview has expired. Call preview_order again and ask for fresh approval.",
                code="confirmation_expired",
                status_code=409,
            )
        conf_id = preview.get("confirmation_id")
        if not isinstance(conf_id, str) or not conf_id:
            raise PolicyViolation(
                "Missing server-issued confirmation_id in preview. Call preview_order again.",
                code="invalid_confirmation_id",
                status_code=409,
            )
        has_first_approval = (
            state.approved_confirmation_id == conf_id
            or is_explicit_order_confirmation(user_message)
        )
        if not has_first_approval:
            raise PolicyViolation(
                "Explicit order confirmation from the user is required (e.g. 'confirm my order'). "
                "Vague responses ('ok', 'sure', 'looks good', 'go ahead') do not authorize placement.",
                code="explicit_confirmation_required",
                status_code=409,
            )
        # Never let Gemini invent or substitute confirmation_id.
        sanitized["confirmation_id"] = conf_id
        fp = preview.get("cart_fingerprint") or ""
        total = float(preview.get("total", 0.0))

        # Bind approvals to the exact preview confirmation_id and cart fingerprint.
        if total > 2000.0:
            hv_ok = (
                state.high_value_approved_confirmation_id == conf_id
                and state.high_value_approved_fingerprint == fp
            )
            if not hv_ok:
                raise PolicyViolation(
                    f"Order total ₹{total:.2f} exceeds ₹2,000. A separate explicit "
                    "high-value confirmation is required before placing the order.",
                    code="high_value_confirmation_required",
                    status_code=409,
                )
            sanitized["high_value_confirmed"] = True
        else:
            sanitized["high_value_confirmed"] = False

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
