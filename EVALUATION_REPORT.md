# Evaluation Report — Twiggy Genie

## 1. Evaluation Summary

Twiggy Genie was evaluated using:
- The supplied 40-intent dataset.
- The deterministic evaluation runner.
- Automated backend tests.
- Frontend type checking and production build.
- Targeted checks against the deployed Render backend and MCP server.

The evaluation distinguishes deterministic guardrail verification from live LLM behavior.

## 2. Dataset

| Dataset component | Count |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample intents | 40 |

Dataset source:
- `dataset/restaurants.json`
- `dataset/dishes.json`
- `dataset/intents.json`

## 3. Deterministic Intent Evaluation

**Runner:** `scripts/eval_intents.py`

| Metric | Result |
|---|---:|
| Total intents | 40 |
| Passed intents | 40 |
| Failed intents | 0 |
| Task success rate | 100% |
| Constraint violations | 0 |
| Average tool calls | 1.0 |
| Average latency | 1.462 ms |
| Evaluation mode | `deterministic_guardrails_only` |
| Live Gemini evaluation | Not performed |
| Real customer ordering | Not tested |
| LLM token cost | Not measured |

### Interpretation

The 40/40 result represents successful execution of the deterministic evaluation checks.

It does not represent:
- 40 successful live Gemini conversations.
- 40 real MCP client sessions.
- Real restaurant deliveries.
- A measured production LLM latency or cost benchmark.

No LLM tokens were consumed by this offline deterministic evaluation.

## 4. Automated Backend Tests

**Command:**

```bash
python -m pytest backend/tests -q
```

**Recorded result:**

- 121 passed.
- 6 skipped.

### Skipped tests

| Test group | Count | Reason |
|---|---:|---|
| PostgreSQL integration tests | 5 | Require `POSTGRES_TEST_URL` |
| Live Gemini function-calling test | 1 | Requires `GEMINI_API_KEY` and network access |
| **Total skipped** | **6** | |

The skipped tests are not counted as passed.

## 5. Frontend Verification

The following frontend checks were completed successfully:

- TypeScript type checking.
- Next.js production build.

## 6. Production Verification

The deployed application was checked using the following production services:

| Component | URL |
|---|---|
| Frontend | https://twiggy-genie-food-ai.vercel.app/ |
| Backend | https://twiggy-genie-api-f1gi.onrender.com/ |
| MCP endpoint | https://twiggy-genie-api-f1gi.onrender.com/mcp/ |
| Readiness endpoint | https://twiggy-genie-api-f1gi.onrender.com/ready |

### Verified checks

- Backend readiness endpoint returned HTTP 200.
- PostgreSQL connectivity was available at the time of verification.
- MCP initialization succeeded.
- MCP tool discovery returned 27 tools.
- All eight mandatory commerce tools were present.
- The evaluation-token contract was checked for vegetarian, Jain, eggetarian and non-vegetarian profiles.
- `build_meal_combo` returned a structured result in an authenticated read-only check.
- `compare_best_value` returned a structured result in an authenticated read-only check.
- The frontend returned HTTP 200.

No real customer order was placed during these checks.

## 7. Known Limitations

### Deterministic versus live AI evaluation

The sample-intent evaluation verifies deterministic application behavior. A complete live Gemini evaluation remains future work.

### PostgreSQL integration coverage

Five PostgreSQL integration tests were skipped because a dedicated `POSTGRES_TEST_URL` was not configured for the test run.

### Allergen data completeness

The synthetic dataset does not contain complete ingredient-level allergen information for every dish. Missing information is treated as unknown and is not presented as a guarantee of safety.

### Delivery ETA

ETA calculation uses preparation time, dispatch buffer and distance-based travel time when the required coordinates are available. If coordinates are missing, the system does not fabricate an ETA and reports the filter as unsupported.

### Budget semantics

Restaurant discovery's `max_budget` filter is based on the cheapest available dish price at a restaurant. It does not guarantee that a complete cart or meal combination will remain under that amount.

### External MCP client compatibility

The production MCP endpoint and tool discovery were checked. Separate end-to-end compatibility testing with every external MCP client, such as Claude Desktop or Cursor, was not part of the recorded final verification.

## 8. Final Assessment

The project demonstrates:
- A deployed FastAPI commerce backend.
- A remote Streamable HTTP MCP server.
- All eight required commerce tools.
- User-scoped authentication and commerce operations.
- Backend-enforced dietary and allergen checks.
- Explicit, expiring checkout confirmation.
- Smart meal combination and best-value comparison.
- A deterministic 40-intent evaluation.
- Automated backend and frontend verification.

The principal remaining evaluation improvements are live Gemini end-to-end testing, PostgreSQL integration execution in a configured environment, and broader external MCP client compatibility testing.

**The results in this report describe the recorded verification run and should not be interpreted as live LLM or real-world delivery benchmarks.**
