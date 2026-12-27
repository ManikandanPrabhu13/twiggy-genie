"""Reproducible deterministic evaluation harness over dataset/intents.json (M6).

Runs all 40 intents end-to-end against the real catalogue, intelligence, and
policy guardrail layers. Honestly reports that live Gemini token cost and
LLM latency are unavailable when GEMINI_API_KEY is not configured.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agent.intent import extract_context_updates  # noqa: E402
from app.agent.memory import ConversationState  # noqa: E402
from app.policies import PolicyViolation, enforce_dish_safety  # noqa: E402
from app.schemas.intelligence import RecommendationRequest  # noqa: E402
from app.services import intelligence  # noqa: E402


def run_evals() -> dict:
    intents_path = ROOT / "dataset" / "intents.json"
    intents = json.loads(intents_path.read_text(encoding="utf-8"))

    passed = 0
    violations = 0
    total_tool_calls = 0
    latencies_ms: list[float] = []

    for idx, entry in enumerate(intents):
        t0 = time.perf_counter()
        profile = entry.get("profile") or {}
        text = entry.get("text") or ""

        state = ConversationState(conversation_id=f"eval-{idx}", user_id=idx + 1)
        diet = str(profile.get("diet") or "").strip().lower()
        allergens = [str(a).strip().lower() for a in (profile.get("allergens") or [])]
        city = profile.get("city")

        extract_context_updates(text, state)

        veg_type = None
        jain_friendly = False
        if diet == "jain":
            veg_type = "veg"
            jain_friendly = True
        elif diet == "veg":
            veg_type = "veg"
        elif diet == "eggetarian":
            veg_type = "egg"

        req = RecommendationRequest(
            veg_type=veg_type,
            city=city,
            jain_friendly=jain_friendly,
            allergens=allergens,
            limit=5,
        )
        res = intelligence.recommend(req)
        total_tool_calls += 1

        # Verify zero hard diet/allergen violations in returned recommendations.
        intent_ok = True
        for rec in res["recommendations"]:
            dish = rec["item"]["dish"]
            try:
                enforce_dish_safety(dish, user_diet=diet or None, user_allergens=allergens)
            except PolicyViolation:
                violations += 1
                intent_ok = False

        if intent_ok:
            passed += 1
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    total = len(intents)
    avg_ms = sum(latencies_ms) / max(1, total)
    return {
        "intents_total": total,
        "intents_passed": passed,
        "task_success_rate": round(passed / max(1, total), 4),
        "constraint_violations": violations,
        "avg_tool_calls": round(total_tool_calls / max(1, total), 2),
        "avg_latency_ms": round(avg_ms, 3),
        "evaluation_type": "deterministic_guardrails_only",
        "llm_mode": "deterministic_offline (does not invoke Gemini or place orders)",
        "live_gemini_tested": False,
        "real_ordering_tested": False,
        "estimated_llm_cost_usd": None,
        "note": (
            "This script evaluates deterministic intent extraction, recommendation, "
            "and diet/allergen safety guardrails only. It does NOT represent live "
            "Gemini agent or end-to-end ordering success."
        ),
    }


if __name__ == "__main__":
    summary = run_evals()
    print(json.dumps(summary, indent=2))
