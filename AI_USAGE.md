# AI Usage Disclosure — Twiggy Genie

This document discloses how AI tools were used during the development of **Twiggy Genie** for **ACCIO OPEN INDIA AI — AI Engineer · Build, Round 2**.

## AI Assistants Used During Development
- **Gemini / Antigravity** — Repository audits, bug root-cause analysis (e.g., `non-vegetarian` regex fix, Neon PostgreSQL `pool_pre_ping`/`pool_recycle` fix, stale session isolation, unified preference resolution), regression test scaffolding, and documentation updates.
- **Claude Code / Cline / OpenRouter** — Earlier frontend implementation, UI styling, and development assistance.

## Runtime AI Model
- **Gemini (`gemini-3.5-flash-lite`)** via the official `google-genai` SDK for natural-language conversation and tool calling in `backend/app/agent/`.

## Human Review & Verification
- All code changes were verified against automated backend tests (`105 passed, 6 skipped`), `git diff --check`, and targeted live Render MCP endpoint checks (without placing real orders or exposing secrets).
- Security and safety controls (Bearer authentication, dietary/allergen enforcement, expiring single-use confirmation IDs, high-value > ₹2,000 approval) are enforced strictly in backend code — never solely via LLM prompts.
