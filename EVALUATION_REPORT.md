# Evaluation Report — Twiggy Genie

## Summary

Twiggy Genie was evaluated across **40 intents** (`dataset/intents.json`) using the reproducible offline harness (`scripts/eval_intents.py`), alongside automated unit/integration tests and targeted live Render MCP checks.

## Deterministic Guardrail Evaluation (`scripts/eval_intents.py`)

| Metric | Result |
|---|---|
| `intents_total` | **40** |
| `intents_passed` | **40** |
| `task_success_rate` | **1.00 (100%)** |
| `constraint_violations` | **0** |
| `avg_tool_calls` | **1.0** |
| `avg_latency_ms` | **0.888 ms** |
| `evaluation_type` | `deterministic_guardrails_only` |
| `live_gemini_tested` | `false` |
| `real_ordering_tested` | `false` |
| `estimated_llm_cost_usd` | `null` (offline; no LLM tokens consumed) |

> **Honesty note:** This 40/40 deterministic result evaluates intent extraction, recommendation filtering, and diet/allergen safety guardrails **only**. It does **not** measure live Gemini tool-calling accuracy or real external food ordering.

## Automated Backend Test Suite (`pytest backend/tests -q`)

- **105 passed, 6 skipped** (10.22s).
- **Skipped (6):**
  - 5 PostgreSQL integration tests (`test_postgres_integration.py`) — require `POSTGRES_TEST_URL`.
  - 1 live Gemini function-calling test (`test_live_gemini_function_calling_cycle`) — requires `GEMINI_API_KEY` and network access.

## Live Deployment Checks (Render)

- `GET /ready` → `200 {"status":"ready","database":"available","catalogue":"synthetic_dataset"}`
- `POST /api/eval/token` → verified fresh isolated users (`User A: nonveg`, `User B: veg`)
- `POST /mcp/` → verified `tools/list`, `search_restaurants(city="Chennai", max_budget=1500)`, `get_menu("R012")`, `add_to_cart(dish_id="D0285", quantity=1)` (auto-created cart), `view_cart`, and `preview_order` (**no order placed**).

## Known Limitations

- **Delivery ETA (`max_eta_minutes`)**: Unsupported — the dataset has no delivery ETA field (only dish `prep_minutes`). Returned honestly in `unsupported_filters`.
- **Allergen / ingredient completeness**: Incomplete in the synthetic dataset. Missing allergen entries mean **unknown**, never certified safe.
- **Budget semantics (`max_budget`)**: Filters restaurants by their cheapest available menu dish price (`menu_dish_prices`), not a guaranteed total meal cost.
- **Frontend build check**: `npm` is not installed in this sandbox environment; `npm run typecheck` and `npm run build` must be verified locally or in Vercel/CI.

## Three-Line Submission Summary

Twiggy Genie is a secure, Gemini-powered AI food discovery and ordering assistant built on FastAPI, PostgreSQL, Next.js, and a Streamable HTTP MCP server with 8 competition-required tools. It enforces per-user Bearer authentication, unified preference resolution with provenance, hard dietary/allergen guardrails, and expiring single-use checkout confirmations with separate approval for orders above ₹2,000. All security controls are enforced in backend code and verified through 105 automated tests, a 40-intent deterministic guardrail evaluation, and live Render MCP checks.
