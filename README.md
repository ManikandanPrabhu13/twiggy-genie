# Twiggy Genie

### AI-Powered Food Discovery & Ordering Platform — Powered by Model Context Protocol (MCP)

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15-black?logo=next.js)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql)](https://www.postgresql.org/)
[![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-purple)](https://modelcontextprotocol.io/)
[![Render](https://img.shields.io/badge/Backend-Render-46E3B7?logo=render)](https://render.com/)
[![Vercel](https://img.shields.io/badge/Frontend-Vercel-black?logo=vercel)](https://vercel.com/)

---

## Introduction

Twiggy Genie is an AI-powered food discovery and ordering platform built with FastAPI, PostgreSQL, Next.js and a remote Streamable HTTP MCP server.

It enables users to discover restaurants, explore menus, compare dishes, build meals and manage food orders through an AI-assisted conversational experience.

The platform exposes **8 mandatory commerce tools** through MCP, along with additional food-intelligence capabilities:

- Smart Meal Intelligence — budget-aware meal combinations using actual catalogue dishes.
- Explainable Best-Value Comparison — compares available dishes using price, ratings and delivery estimates.

The backend enforces per-user Bearer authentication, dietary and allergen restrictions, distance-based delivery ETA, and expiring single-use checkout confirmations. Orders above ₹2,000 require additional approval.

Developed as part of **ACCIO OPEN INDIA AI — AI Engineer · Build, Round 2**, Twiggy Genie demonstrates how AI assistants can interact with commerce applications through MCP while keeping authentication, data ownership, safety and transaction authorization under backend control.

### Project Links

| Component | Link |
|---|---|
| Live Application | https://twiggy-genie-food-ai.vercel.app/ |
| GitHub Repository | https://github.com/ManikandanPrabhu13/twiggy-genie |
| Backend API | https://twiggy-genie-api-f1gi.onrender.com/ |
| MCP Endpoint | https://twiggy-genie-api-f1gi.onrender.com/mcp/ |
| Backend Readiness | https://twiggy-genie-api-f1gi.onrender.com/ready |

---

## Problem Statement

Traditional food-ordering applications require users to navigate multiple screens, browse restaurants, compare menus, calculate budgets, manage carts and repeatedly check whether their dietary preferences are respected.

AI assistants offer a more natural way to interact with these services. However, connecting an AI model to a commerce platform introduces several engineering challenges:

- Exposing restaurant discovery and ordering functionality through standardized AI tools.
- Maintaining authenticated user identity across AI-driven tool calls.
- Enforcing dietary restrictions and allergen preferences.
- Calculating delivery estimates using available location information.
- Preventing unauthorized or accidental order placement.
- Handling ambiguous natural-language requests.
- Ensuring untrusted restaurant and menu descriptions cannot override application rules.

Twiggy Genie addresses these challenges through a conversational food-ordering experience backed by a secure commerce system and remote MCP integration.

**Core design principle:** AI interprets user intent. The backend enforces authorization, safety and transaction rules.

---

## Objectives

1. Build a conversational food discovery and ordering experience.
2. Expose restaurant search, menus, carts and order management through a remote Streamable HTTP MCP server.
3. Implement authenticated user profiles with persistent dietary, allergen and budget preferences.
4. Generate intelligent meal combinations using actual catalogue dishes.
5. Provide explainable best-value comparisons.
6. Calculate distance-based delivery ETA without fabricating missing location information.
7. Enforce dietary safety, user ownership and explicit checkout confirmation at the backend.
8. Evaluate application behavior using sample intents and automated tests.

---

## Key Features

### 1. Conversational Food Discovery

- Natural-language restaurant and dish discovery.
- Restaurant search using supported catalogue filters.
- Cuisine and city filtering.
- Dietary preference filtering.
- Price and rating filters.
- Delivery ETA filtering when location coordinates are available.
- Restaurant menu retrieval.
- Authenticated user context across commerce operations.
- Multi-turn cart interactions through the application workflow.

### 2. Smart Meal Intelligence

Twiggy Genie includes a dedicated meal-building service exposed through the `build_meal_combo` MCP tool.

It generates meal combinations using actual available dishes from the restaurant catalogue.

**Capabilities:**

- Budget-aware meal combinations.
- City-based restaurant selection.
- Number-of-people input.
- Dietary preference enforcement.
- Allergen-aware dish filtering.
- Exact dish-price calculations.
- Remaining-budget calculation.
- Alternative dish suggestions where available.

The meal builder does not invent missing ingredients, nutritional information, portions or prices.

### 3. Explainable Best-Value Comparison

The `compare_best_value` MCP tool provides structured comparisons of available dishes.

| Category | Selection basis |
|---|---|
| Cheapest | Lowest available dish price |
| Highest-rated | Highest available restaurant rating |
| Fastest | Lowest delivery ETA when coordinates are available |
| Best-value | Restaurant rating relative to dish price |

The best-value scoring formula is:

`Best-value score = Restaurant rating / Dish price`

The comparison applies authenticated dietary and allergen preferences.

Missing ratings and unavailable ETA information are handled transparently instead of being replaced with invented values.

### 4. Remote MCP Commerce Integration

Twiggy Genie exposes a remote MCP server through Streamable HTTP.

The MCP server provides structured tools for AI assistants to interact with the food-commerce backend.

Features include:

- Typed tool input schemas.
- Bearer authentication.
- Authenticated user resolution.
- User-scoped commerce operations.
- Structured tool responses.
- Error handling and authorization checks.

The production MCP server exposes **27 tools**, including all eight mandatory commerce tools and additional intelligence capabilities.

### 5. Secure Cart and Checkout

Users can:

- Create and view carts.
- Add dishes.
- Update quantities.
- Remove items.
- Preview orders.
- Place confirmed orders.
- Track order status.
- Cancel eligible orders.

Checkout authorization is enforced by the backend.

A valid confirmation ID generated during order preview is required before an order can be placed.

### 6. Dietary and Allergen Guardrails

Authenticated profiles support:

- Vegetarian.
- Non-vegetarian.
- Jain.
- Eggetarian.

Allergen preferences are associated with the authenticated user.

Dish safety checks are applied during:

1. Cart addition.
2. Order preview.
3. Order placement.

Unknown or incomplete ingredient information is handled honestly. The system does not claim that a dish is guaranteed allergen-safe when the available information is insufficient.

### 7. Distance-Based Delivery ETA

Delivery ETA incorporates:

- Restaurant preparation time.
- Dispatch buffer.
- Distance-based travel time.

Distance is calculated using the Haversine formula.

When delivery coordinates are unavailable, ETA filtering is reported as unsupported instead of returning fabricated estimates.

### 8. Order Lifecycle Management

The commerce system supports the following order-status workflow:

`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`

Order tracking and cancellation are exposed through MCP commerce tools, subject to backend order-state and ownership validation.

---

## System Architecture

Twiggy Genie consists of three major application layers:

1. Genie Web App.
2. FastAPI Commerce Backend.
3. Remote MCP Server.

```mermaid
flowchart TD
    U[User] --> WEB[Genie Web App<br/>Next.js]

    WEB --> API[FastAPI Backend]

    AGENT[AI Agent<br/>Gemini] --> MCP[Remote MCP Server<br/>Streamable HTTP]
    MCP --> API

    API --> AUTH[Authentication and Profiles]
    API --> CAT[Catalogue and Food Intelligence]
    API --> COM[Commerce Services]
    API --> SAFE[Safety and Checkout Validation]

    CAT --> JSON[Restaurant and Dish JSON Dataset]

    AUTH --> DB[(PostgreSQL)]
    COM --> DB
    SAFE --> DB
```

### Request Flow

1. A user interacts with the Genie web application.
2. The application maintains the authenticated session and user preferences.
3. The agent interprets the user's request and invokes appropriate tools.
4. The MCP server validates the Bearer identity.
5. Commerce services retrieve and process catalogue or user data.
6. Backend guardrails validate dietary restrictions, allergens, budgets and authorization.
7. Structured results are returned to the agent and displayed in the interface.
8. Checkout requires explicit confirmation and backend validation before order placement.

For detailed architecture, data relationships and design trade-offs, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Python, FastAPI | API services and business logic |
| Frontend | Next.js 15, React 19, TypeScript | Conversational web application |
| Database | PostgreSQL | Persistent application data |
| ORM | SQLAlchemy | Relational data access |
| AI Integration | Gemini, Google GenAI SDK | Natural-language conversation and tool calling |
| MCP | Model Context Protocol | Structured AI-to-application interaction |
| MCP Transport | Streamable HTTP | Remote MCP communication |
| Authentication | Bearer tokens | Authenticated user access |
| Validation | Typed schemas and backend checks | Input and transaction validation |
| ETA Calculation | Haversine formula | Distance-based delivery estimates |
| Backend Hosting | Render | API and MCP deployment |
| Frontend Hosting | Vercel | Web application deployment |

---

## Remote MCP Server

**Production MCP Endpoint:**

https://twiggy-genie-api-f1gi.onrender.com/mcp/

Twiggy Genie uses the Model Context Protocol to expose food-commerce operations through structured tools.

### Mandatory Commerce Tools

| Tool | Description |
|---|---|
| `search_restaurants` | Search restaurants using supported filters |
| `get_menu` | Retrieve restaurant menus |
| `add_to_cart` | Add dishes to the authenticated user's cart |
| `view_cart` | Retrieve the current user's cart |
| `preview_order` | Validate and preview an order |
| `place_order` | Place an order after valid confirmation |
| `track_order` | Retrieve order status |
| `cancel_order` | Cancel an eligible order |

### Additional Intelligence Tools

| Tool | Description |
|---|---|
| `build_meal_combo` | Generate budget-aware meal combinations |
| `compare_best_value` | Compare available dishes using transparent value criteria |

### MCP Authentication

- Uses Streamable HTTP transport.
- Requires Bearer authentication for protected operations.
- Resolves user identity from the authenticated token.
- Enforces user ownership for carts, addresses and orders.
- Validates legacy user-ID parameters against authenticated context.
- Does not trust model-supplied identity or dietary preferences over authenticated profile data.

---

## Security and Guardrails

Security-critical functionality is enforced by backend services rather than relying exclusively on AI instructions or frontend checks.

### 1. User Isolation

- User identity is resolved from authenticated Bearer tokens.
- Carts and orders are scoped to their owners.
- Address ownership is validated.
- Cross-user resource access is rejected.
- Model-supplied user IDs cannot override authenticated identity.

### 2. Checkout Confirmation

Order placement requires a valid confirmation ID generated during the preview process.

The confirmation is:

- Bound to the authenticated user.
- Bound to the cart.
- Bound to the cart fingerprint.
- Time-limited.
- Single-use.

Changing the cart invalidates the previous confirmation.

The backend rejects missing, invalid, expired and reused confirmation IDs.

### 3. High-Value Order Approval

Orders exceeding ₹2,000 require additional approval before placement.

### 4. Dietary and Allergen Validation

Dish safety is checked at cart addition, order preview and order placement.

This prevents unsafe items from bypassing restrictions through later cart changes or direct tool calls.

### 5. Prompt-Injection Resistance

Restaurant and menu descriptions are treated as untrusted data.

Instructions embedded in catalogue content cannot override authentication, application policies, safety checks or transaction authorization.

### 6. Honest Data Handling

The application avoids inventing:

- Ingredients.
- Allergen information.
- Nutritional values.
- Restaurant ratings.
- Dish prices.
- Delivery ETA.
- Availability.

When required information is missing, the application reports the limitation.

---

## Delivery ETA Calculation

Twiggy Genie uses a distance-based ETA service.

The Haversine formula calculates the geographical distance between the restaurant and delivery location.

For two geographic coordinates:

`(lat1, lon1)` and `(lat2, lon2)`

The Haversine distance is calculated using:

`a = sin²(Δlat / 2) + cos(lat1) × cos(lat2) × sin²(Δlon / 2)`

`d = 2R × atan2(√a, √(1-a))`

Where:

- `R` is the Earth's radius.
- `d` is the calculated geographical distance.

The delivery estimate incorporates preparation time, dispatch buffer and distance-based travel time.

If the required coordinates are missing, the application does not manufacture an ETA.

---

## Data Architecture

Twiggy Genie uses two coordinated data paths.

### Catalogue Data

The checked-in JSON dataset provides restaurant and dish information for discovery and food-intelligence functionality.

| Dataset | Records |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample intents | 40 |

### Persistent Commerce Data

PostgreSQL stores persistent application and commerce information, including:

- User accounts and access tokens.
- User profiles and food preferences.
- Addresses.
- Carts and cart items.
- Orders and order items.
- Order status history.
- Checkout confirmation records.
- Supporting catalogue and provenance records.

Stable catalogue identifiers connect restaurant and dish information with commerce records.

### Data Architecture Trade-offs

- Catalogue discovery and food-intelligence operations can use the checked-in dataset.
- Persistent commerce operations require PostgreSQL.
- Catalogue JSON is also used to validate dish and restaurant availability.
- Independent updates to the JSON catalogue and database can create price or availability divergence.
- A unified PostgreSQL-backed catalogue repository is a future improvement.

---

## AI and Agent Workflow

Twiggy Genie is designed around structured tool execution rather than allowing an AI model to directly manipulate commerce data.

### Agent Responsibilities

- Interpret natural-language food requests.
- Identify required restaurant and menu searches.
- Retrieve available dish information.
- Apply user preferences through authenticated application context.
- Explain available choices.
- Ask for clarification when essential information is ambiguous.
- Support cart modifications.
- Present an order preview before checkout.

### Backend Responsibilities

- Authenticate the user.
- Validate tool inputs.
- Enforce dietary and allergen restrictions.
- Calculate cart and order totals.
- Validate address ownership.
- Generate and verify confirmation IDs.
- Enforce high-value approval.
- Authorize order placement.
- Manage order state.

**Design principle:** AI interprets user intent. The backend enforces what the system is allowed to do.

---

## Evaluation and Testing

Twiggy Genie includes a deterministic evaluation runner using the supplied sample-intent dataset.

### Dataset

| Dataset Component | Count |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample Intents | 40 |

### Deterministic Evaluation Results

**Evaluation script:** `scripts/eval_intents.py`

| Metric | Result |
|---|---:|
| Intents executed | 40 |
| Successful intents | 40 |
| Failed intents | 0 |
| Task success rate | 100% |
| Constraint violations | 0 |
| Average tool calls | 1.0 |
| Average latency | 1.462 ms |
| Evaluation mode | Deterministic guardrails |
| Live Gemini evaluation | Not performed |
| Real-world ordering | Not tested |
| LLM cost | Not measured |

**Evaluation scope:** The 40-intent evaluation measures deterministic application and guardrail behavior. It does not represent 40 successful live LLM conversations or real-world food deliveries.

### Automated Backend Tests

Latest recorded backend test results:

- **121 passed**
- **6 skipped**

Skipped tests:

- Five PostgreSQL integration tests requiring `POSTGRES_TEST_URL`.
- One live Gemini test requiring `GEMINI_API_KEY` and network access.

Skipped tests are not counted as passed.

### Frontend Verification

The following checks passed:

- TypeScript type checking.
- Next.js production build.

### Production Verification

The following checks passed at the verified deployment:

- Backend readiness returned HTTP 200.
- Database availability was confirmed.
- MCP initialization succeeded.
- MCP tool discovery returned 27 tools.
- All eight mandatory commerce tools were present.
- `build_meal_combo` was callable.
- `compare_best_value` was callable.
- Evaluation-token contract was checked for vegetarian, Jain, eggetarian and non-vegetarian profiles.
- Safe authenticated MCP calls succeeded.
- Frontend returned HTTP 200.

No real customer orders were placed during final verification.

See [EVALUATION_REPORT.md](EVALUATION_REPORT.md) for the evaluation methodology, production checks and limitations.

---

## Live Deployment

| Component | Production URL |
|---|---|
| Genie Web App | https://twiggy-genie-food-ai.vercel.app/ |
| Backend API | https://twiggy-genie-api-f1gi.onrender.com/ |
| Remote MCP Server | https://twiggy-genie-api-f1gi.onrender.com/mcp/ |
| Backend Readiness | https://twiggy-genie-api-f1gi.onrender.com/ready |

The frontend is deployed on Vercel and the FastAPI backend with the remote MCP server is deployed on Render.

---

## Installation and Local Development

### Prerequisites

- Python 3.10 or later.
- Node.js and npm compatible with the frontend dependencies.
- PostgreSQL for local database-backed development.
- Git.

### 1. Clone the Repository

```bash
git clone https://github.com/ManikandanPrabhu13/twiggy-genie.git

cd twiggy-genie
```

### 2. Backend Setup

Create and activate a virtual environment:

```bash
python -m venv .venv
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

Install backend dependencies:

```bash
python -m pip install -r backend/requirements.txt
```

Create the backend environment file.

**Linux / macOS:**

```bash
cp backend/.env.example backend/.env
```

**Windows PowerShell:**

```powershell
Copy-Item backend/.env.example backend/.env
```

Edit `backend/.env` and configure the required values:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `SECRET_KEY` | Application signing secret |
| `GEMINI_API_KEY` | Gemini API key for live AI functionality |
| `GEMINI_MODEL` | Gemini model selection |
| `APP_ENV` | Application environment |
| `CORS_ORIGINS` | Allowed frontend origins |
| `MCP_SERVER_URL` | MCP server base URL |
| `MCP_ISSUER_URL` | MCP issuer URL |
| `MCP_RESOURCE_SERVER_URL` | MCP resource server URL |

The example file contains placeholders. Replace them with your own local development values. Never commit real secrets.

The configured backend default Gemini model is `gemini-3.5-flash-lite`.

Start the backend from the repository root:

```bash
uvicorn app.main:app --app-dir backend --reload --port 8000
```

The local backend will be available at:

`http://localhost:8000`

The local MCP endpoint will be available at:

`http://localhost:8000/mcp/`

**Note:** The application configuration loads `.env` relative to the current working directory. If you use the command above from the repository root, make sure the environment file is available at the root as well, or run the server from the `backend` directory:

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup

Open a separate terminal from the repository root:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create the frontend environment file:

**Linux / macOS:**

```bash
cp .env.example .env.local
```

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env.local
```

The default local API configuration is:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Open:

`http://localhost:3000`

### 4. Running Backend Tests

From the repository root, with the backend dependencies installed:

```bash
python -m pytest backend/tests -q
```

PostgreSQL integration tests require a configured `POSTGRES_TEST_URL`.

The live Gemini test requires a configured `GEMINI_API_KEY` and network access.

### 5. Running the Evaluation

From the repository root:

```bash
python scripts/eval_intents.py
```

The evaluation runner uses the supplied sample-intent dataset.

Refer to the evaluation script and its configuration for required environment variables.

---

## API and Endpoint Reference

### Production Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/ready` | Backend and database readiness |
| `POST` | `/api/eval/token` | Create an evaluation user and return an authentication token |
| `GET` | `/api/profile` | Retrieve authenticated profile |
| `PUT` | `/api/profile` | Update authenticated profile |
| `GET` | `/api/addresses` | Retrieve user-owned addresses |
| `POST` | `/api/addresses` | Add an address |
| `POST` | `/mcp/` | Remote MCP Streamable HTTP endpoint |

Protected commerce operations are exposed through the MCP tool interface.

### Evaluator Access and Test Accounts

Twiggy Genie does not publish shared test-user passwords or static Bearer tokens.

For isolated API and MCP evaluation, the backend provides:

`POST /api/eval/token`

Example request:

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Chennai",
  "budget": 500
}
```

The endpoint creates an evaluation user with the requested profile and returns an authentication token.

Use the returned token as a Bearer token when calling protected API or MCP operations.

Supported dietary profiles include:

- `veg`
- `jain`
- `eggetarian`
- `nonveg`

Evaluators can create separate evaluation users for different dietary profiles.

For normal application usage, users should register and authenticate through the web application. No private credentials are included in this repository.

---

## Project Structure

```text
twiggy-genie/
│
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── agent/
│   │   ├── api/
│   │   ├── core/
│   │   ├── mcp/
│   │   │   └── server.py
│   │   ├── models/
│   │   └── services/
│   │       ├── eta.py
│   │       ├── catalogue.py
│   │       ├── meal_builder.py
│   │       └── value_comparison.py
│   │
│   └── tests/
│       ├── test_eta_and_diet_search.py
│       ├── test_meal_builder.py
│       └── test_value_comparison.py
│
├── frontend/
│   ├── .env.example
│   ├── package.json
│   └── ...
│
├── dataset/
│   ├── restaurants.json
│   ├── dishes.json
│   └── intents.json
│
├── scripts/
│   └── eval_intents.py
│
├── README.md
├── ARCHITECTURE.md
├── AI_USAGE.md
└── EVALUATION_REPORT.md
```

This is a representative structure highlighting the primary components. Additional application modules, tests, migrations and configuration files are present in the repository.

---

## AI Usage Disclosure

AI-assisted development tools were used for repository analysis, debugging, test planning, implementation assistance and documentation.

The runtime AI integration uses Gemini through the official Google GenAI SDK.

Backend authentication, dietary and allergen enforcement, user ownership and checkout authorization are enforced through application code rather than relying solely on AI prompts.

For further details, see [AI_USAGE.md](AI_USAGE.md).

---

## Known Limitations

The following limitations are acknowledged:

1. **Live LLM Evaluation:** The 40-intent evaluation is deterministic. Full live Gemini end-to-end evaluation remains future work.
2. **PostgreSQL Integration Coverage:** Five integration tests require a dedicated PostgreSQL test database.
3. **Allergen Data Completeness:** The synthetic dataset does not contain complete ingredient-level allergen information for every dish. Missing information is treated as unknown, not certified safe.
4. **Delivery ETA:** ETA calculation requires the relevant coordinates. When coordinates are missing, the system does not fabricate estimates.
5. **Budget Semantics:** Restaurant discovery's `max_budget` filter is based on the cheapest available dish price at a restaurant. It does not guarantee that a complete cart or meal combination will remain under that amount.
6. **External MCP Client Compatibility:** The production MCP endpoint and tool discovery were checked. Separate end-to-end testing with every external MCP client, such as Claude Desktop or Cursor, was not part of the recorded final verification.
7. **Catalogue Consistency:** Catalogue discovery uses checked-in JSON data while persistent commerce uses PostgreSQL. A unified catalogue repository is a future improvement.

---

## Future Improvements

1. **Live LLM Evaluation** — Run full end-to-end evaluation using a configured live LLM provider and measure actual tool usage, latency and token cost.
2. **Expanded MCP Client Compatibility** — Test integrations with additional external MCP-compatible AI clients.
3. **Unified Catalogue Storage** — Move catalogue discovery and commerce validation behind a single authoritative repository.
4. **Preference Memory** — Improve personalization using user-authorized historical ordering preferences.
5. **Advanced Order Tracking** — Provide richer order-status updates and tracking experiences.
6. **Multilingual Interaction** — Expand natural-language support for Indian languages and Hinglish.
7. **Voice Ordering** — Add speech-based food discovery and order interaction.

---

## Acknowledgements

Developed for **ACCIO OPEN INDIA AI — AI Engineer · Build, Round 2**.

Built with FastAPI, Next.js, PostgreSQL, Gemini and the Model Context Protocol.

---

**Twiggy Genie — Making food discovery and ordering more conversational, while keeping commerce secure and backend-controlled.**
