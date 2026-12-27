# Twiggy Genie

AI food discovery, intelligence, and safe commerce assistant built for **ACCIO OPEN INDIA AI — AI Engineer · Build, Round 2**.

## Architecture

- **Backend**: FastAPI, SQLAlchemy / Alembic, PostgreSQL (`asyncpg`), `google-genai` (Gemini), Streamable HTTP MCP server at `/mcp`.
- **Frontend**: Next.js 15, React 19, TypeScript, Tailwind CSS.
- **MCP Tools (8 competition-allowlisted)**:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`

## Security & Safety Guarantees

- **Per-user Bearer authentication**: Verified tokens on `/api/profile`, `/api/chat`, and `/mcp`. Model-supplied `user_id`, `user_diet`, and `user_allergens` arguments are stripped server-side.
- **Hard dietary & allergen enforcement**: Veg, Jain, eggetarian, non-veg, and listed allergen restrictions are enforced before items enter a cart.
- **Prompt-injection resistance**: Catalogue descriptions are treated strictly as untrusted data and flagged when instruction-like content is detected.
- **Checkout confirmation binding**:
  - `preview_order` issues an expiring, single-use `confirmation_id` bound to `(user_id, cart_id, cart_fingerprint)`.
  - Cart mutations after preview invalidate the previous confirmation.
  - Vague replies (`"ok"`, `"sure"`, `"looks good"`) are rejected; explicit confirmation is required.
  - Orders above ₹2,000 require a separate explicit high-value approval message.
- **Cross-user isolation**: Users cannot view, modify, place, track, or cancel another user's carts or orders.

## Setup

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Fill in SECRET_KEY, DATABASE_URL, GEMINI_API_KEY
alembic -c alembic.ini upgrade head
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
cp .env.example .env.local  # Set NEXT_PUBLIC_API_BASE_URL
npm run dev
```

## Verification

- **Backend tests**:
  ```bash
  backend/.venv/bin/python -m pytest backend/tests -q
  ```
- **Deterministic guardrail evaluation** (offline; does not invoke Gemini or place orders):
  ```bash
  backend/.venv/bin/python scripts/eval_intents.py
  ```
- **Live Gemini integration test** (requires `GEMINI_API_KEY` and network access):
  ```bash
  backend/.venv/bin/python -m pytest backend/tests/test_live_gemini_integration.py -v
  ```
- **PostgreSQL integration tests** (requires `POSTGRES_TEST_URL`):
  ```bash
  backend/.venv/bin/pytest -v backend/tests/test_postgres_integration.py
  ```

## Deployment

See [docs/deployment.md](docs/deployment.md) for required production environment variables, Alembic migrations, and Render / Vercel / managed PostgreSQL setup.

## Known Limitations

- In this sandbox environment, `npm` is not installed (so `npm run typecheck` and `npm run build` must be run locally or in CI).
- Live Gemini API tests (`GEMINI_API_KEY`) and live PostgreSQL integration tests (`POSTGRES_TEST_URL`) are skipped when those variables are absent.
- `scripts/eval_intents.py` evaluates deterministic intent extraction, recommendations, and diet/allergen guardrails only — it does **not** measure live Gemini tool-calling success.

## AI Usage Disclosure

AI coding assistants (Antigravity / Gemini, Cline, and OpenRouter-assisted development) were used to accelerate repository audits, test scaffolding, and documentation. All code changes were reviewed and verified against automated tests.
