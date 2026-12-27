# AI Usage Disclosure — Twiggy Genie

## Project

**Twiggy Genie**  
**Challenge:** ACCIO OPEN INDIA AI — AI Engineer · Build, Round 2

This document describes how AI-assisted development tools were used during the development of Twiggy Genie.

## 1. AI-Assisted Development Tools

### Gemini / Antigravity

Used for:
- Repository analysis and implementation reviews.
- Debugging and root-cause analysis.
- Identifying edge cases in dietary and allergen filtering.
- Reviewing authentication and user-session isolation.
- Regression-test planning and test scaffolding.
- Documentation drafting and consistency checks.

### Claude Code / Cline / OpenRouter

Used during earlier development for:
- Frontend implementation assistance.
- UI styling and component development.
- Code suggestions and debugging support.

AI-generated suggestions were reviewed and tested before being retained in the project.

## 2. Runtime AI Integration

Twiggy Genie integrates Gemini through the official Google GenAI SDK for natural-language conversation and tool-calling workflows.

The configured default model in the backend application is:

`gemini-3.5-flash-lite`

The model configuration can be changed through the `GEMINI_MODEL` environment variable.

The AI agent is responsible for interpreting user requests and selecting appropriate application tools. It does not independently authorize transactions or override backend safety rules.

## 3. Human Review and Engineering Responsibility

The project implementation, integration decisions, testing and final verification were reviewed as part of development.

Security-sensitive behavior is enforced by backend code rather than relying exclusively on AI-generated instructions.

This includes:
- Bearer authentication and server-derived user identity.
- User-scoped cart, address and order access.
- Dietary and allergen validation.
- Expiring, single-use checkout confirmation IDs.
- Cart-fingerprint validation.
- Additional approval for orders above ₹2,000.
- Treatment of restaurant and menu descriptions as untrusted data.

## 4. Verification Performed

The final recorded verification included:

| Verification | Result |
|---|---|
| Backend automated tests | 121 passed, 6 skipped |
| `git diff --check` | Passed |
| Frontend TypeScript typecheck | Passed |
| Frontend production build | Passed |
| Deterministic sample-intent evaluation | 40/40 passed |
| Constraint violations in evaluation | 0 |
| Production backend readiness | HTTP 200 |
| Production MCP tool discovery | 27 tools |

Six backend tests were skipped because their required external configuration was unavailable:
- Five PostgreSQL integration tests require `POSTGRES_TEST_URL`.
- One live Gemini function-calling test requires `GEMINI_API_KEY` and network access.

## 5. Evaluation Scope and Limitations

The 40-intent evaluation uses the deterministic evaluation runner at:

`scripts/eval_intents.py`

It verifies deterministic intent and guardrail behavior. It is not a live LLM conversation benchmark.

The final verification did not include:
- 40 live Gemini conversations.
- Real restaurant delivery.
- Real customer order placement.
- Measured live LLM token cost.

No real customer orders were placed during final verification.

## 6. Development Principle

AI tools were used to assist development, analysis and documentation. Final implementation choices, integration, verification and project responsibility remain with the developer.

The backend remains the authority for authentication, data ownership, dietary and allergen safety, and transaction authorization.
