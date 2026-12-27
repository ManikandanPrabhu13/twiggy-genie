# Twiggy Genie
### AI-Powered Food Discovery & Ordering Platform — Powered by Model Context Protocol (MCP)

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-Frontend-black?logo=next.js)](https://nextjs.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql)](https://postgresql.org)
[![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-7C3AED)](https://modelcontextprotocol.io/)
[![Render](https://img.shields.io/badge/Backend-Render-46E3B7?logo=render)](https://render.com/)
[![Vercel](https://img.shields.io/badge/Frontend-Vercel-black?logo=vercel)](https://vercel.com/)

---

## Introduction

**Twiggy Genie** is an AI-powered food discovery and ordering platform built with FastAPI, PostgreSQL, Next.js and a remote Streamable HTTP MCP server exposing 8 mandatory commerce tools, plus Smart Meal Intelligence and explainable best-value comparisons.

It enables conversational restaurant discovery, menu exploration, budget-aware meal building and order management through structured AI tool interactions.

The platform enforces per-user Bearer authentication, dietary and allergen guardrails, distance-based delivery ETA, and expiring single-use checkout confirmations with additional approval for orders above ₹2,000.

Developed as part of **Open India AI — AI Engineer · Build**, Twiggy Genie demonstrates how AI assistants can interact with commerce applications through MCP while keeping authentication, data ownership, safety and transaction authorization under backend control.

The implementation is verified through **121 automated tests, a 40-intent deterministic evaluation and live Render/Vercel deployments**.

---

## Problem Statement

Food ordering applications traditionally require users to navigate multiple screens, browse restaurants, compare menus, calculate budgets, manage carts and repeatedly check whether their preferences are respected.

AI assistants offer a more natural way to interact with these services, but connecting an AI model to a commerce platform introduces important engineering challenges:

- Exposing restaurant discovery and ordering functionality through standardized AI tools.
- Maintaining authenticated user identity across AI-driven tool calls.
- Enforcing dietary restrictions and allergen preferences.
- Calculating realistic delivery estimates using available location information.
- Preventing unauthorized or accidental order placement.
- Handling ambiguous natural-language requests without silently assuming important information.
- Ensuring untrusted restaurant and menu descriptions cannot override application rules.

Twiggy Genie addresses these challenges by combining a conversational food-ordering experience with a backend-controlled commerce system and remote MCP integration.

The central design principle is that AI can interpret user intent, but the backend remains responsible for authorization, safety and transaction enforcement.

---

## Objectives

1. Build a conversational food discovery and ordering experience using structured AI tool interactions.
2. Expose restaurant search, menus, carts and order management through a remote Streamable HTTP MCP server.
3. Implement authenticated user profiles with persistent dietary, allergen and budget preferences.
4. Develop intelligent meal combinations using actual catalogue dishes and budget constraints.
5. Provide explainable best-value dish comparisons using available prices, ratings and delivery estimates.
6. Implement distance-based delivery ETA without fabricating missing location information.
7. Enforce dietary safety, allergen restrictions, user ownership and explicit checkout confirmation at the backend.
8. Evaluate application behavior using the supplied sample-intent dataset and automated tests.

---

## Key Features

### 1. Conversational Food Discovery

- Enables natural-language restaurant and dish discovery.
- Searches restaurants using supported catalogue filters.
- Supports cuisine, city, dietary preference, price, rating and delivery ETA filters.
- Retrieves restaurant menus and dish information.
- Maintains authenticated user context across commerce operations.
- Supports multi-turn cart interactions through the application workflow.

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

It evaluates four recommendation categories:

| Category | Selection basis |
|---|---|
| Cheapest | Lowest available dish price |
| Highest-rated | Highest available restaurant rating |
| Fastest | Lowest delivery ETA when location coordinates are available |
| Best-value | Restaurant rating relative to dish price |

The best-value scoring formula is:

`Best-value score = Restaurant rating / Dish price`

The comparison applies authenticated dietary and allergen preferences.

Missing ratings and unavailable ETA information are handled transparently instead of being replaced with invented values.

### 4. Remote MCP Commerce Integration

Twiggy Genie exposes a remote MCP server through Streamable HTTP.

The MCP server provides structured tools for AI assistants to interact with the food-commerce backend.

It includes:

- Typed tool input schemas.
- Bearer authentication.
- Authenticated user resolution.
- User-scoped commerce operations.
- Tool execution and structured responses.
- Error handling and authorization checks.

The production MCP server exposes 27 tools, including all eight mandatory commerce tools and additional intelligence capabilities.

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

The system requires a valid confirmation ID generated during order preview before an order can be placed.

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

The commerce system supports an order-status workflow:

`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`

Order tracking and cancellation are exposed through MCP commerce tools, subject to backend order-state and ownership validation.

---

## System Architecture

Twiggy Genie consists of three major application layers: the frontend, backend commerce services and remote MCP integration.

```text
                         USER
                           |
                           v
              +--------------------------+
              |       GENIE WEB APP      |
              |          Next.js         |
              |                          |
              |  Conversational Interface|
              |  User Authentication     |
              |  Profile & Preferences   |
              |  Cart & Order Preview    |
              |  Tool Activity           |
              +------------+-------------+
                           |
                           | HTTP / JSON
                           v
              +--------------------------+
              |      FASTAPI BACKEND     |
              |                          |
              | Authentication           |
              | User Profiles             |
              | Address Management        |
              | Commerce API              |
              | Cart & Order Services     |
              | Safety Validation         |
              +-------------+------------+
                            |
               +------------+------------+
               |                         |
               v                         v
    +----------------------+  +----------------------+
    | COMMERCE SERVICES    |  | REMOTE MCP SERVER    |
    |                      |  |                      |
    | Restaurant Catalogue |  | Streamable HTTP      |
    | Menu Retrieval       |  | Bearer Authentication|
    | Cart Management      |  | Typed Tool Schemas   |
    | Order Management     |  | Tool Execution       |
    | Delivery ETA         |  |                      |
    +-----------+----------+  +-----------+----------+
                |                         |
                +------------+------------+
                             |
                             v
                +------------------------+
                | CATALOGUE & DATA       |
                |                        |
                | 120 Restaurants        |
                | 3,000 Dishes            |
                | 40 Sample Intents       |
                +------------------------+
```

### Request Flow

1. A user interacts with the Genie web application.
2. The application maintains the authenticated session and user preferences.
3. The agent interprets the user's request and invokes appropriate tools.
4. The MCP server validates the Bearer identity.
5. Commerce services retrieve and process the relevant catalogue or user data.
6. Backend guardrails validate dietary restrictions, allergens, budgets and authorization.
7. Structured results are returned to the agent and displayed in the interface.
8. Checkout requires an explicit confirmation and backend validation before order placement.

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Python, FastAPI | API services and business logic |
| Frontend | Next.js | Conversational web application |
| Database | PostgreSQL | Persistent application data |
| AI Integration | Model Context Protocol | Structured AI-to-application interaction |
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

**Design principle:**

AI interprets user intent. The backend enforces what the system is allowed to do.

---

## Evaluation and Testing

Twiggy Genie includes a deterministic evaluation runner using the supplied sample-intent dataset.

### Dataset

| Dataset Component | Count |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample Intents | 40 |

### Evaluation Results

Evaluation script:

`scripts/eval_intents.py`

Latest verified results:

| Metric | Result |
|---|---:|
| Intents Executed | 40 |
| Successful Intents | 40 |
| Failed Intents | 0 |
| Constraint Violations | 0 |
| Average Tool Calls | 1.0 |
| Average Latency | 1.462 ms |
| Evaluation Mode | Deterministic Guardrails |
| Live Gemini Evaluation | Not Performed |
| Real-World Ordering | Not Tested |
| Evaluation Cost | Unmeasured |

**Evaluation methodology:** The 40-intent evaluation measures deterministic application and guardrail behavior. It does not represent 40 successful live LLM conversations or real-world food deliveries.

### Automated Backend Tests

Latest verified backend test results:

- **121 passed**
- **6 skipped**

Skipped tests:

- Five PostgreSQL integration tests requiring `POSTGRES_TEST_URL`.
- One live Gemini test requiring `GEMINI_API_KEY`.

### Frontend Verification

The following checks passed:

- TypeScript type checking.
- Next.js production build.

### Code Quality

- `git diff --check` passed.
- Working tree was clean at the verified commit.
- Production backend and frontend availability were checked.

---

## Live Deployment

| Component | Production URL |
|---|---|
| Genie Web App | https://twiggy-genie-food-ai.vercel.app/ |
| Backend API | https://twiggy-genie-api-f1gi.onrender.com/ |
| Remote MCP Server | https://twiggy-genie-api-f1gi.onrender.com/mcp/ |
| Backend Readiness | https://twiggy-genie-api-f1gi.onrender.com/ready |

### Production Verification

The following checks passed at the verified deployment:

- Backend readiness returned HTTP 200.
- Database availability was confirmed.
- MCP initialization succeeded.
- MCP tool discovery returned 27 tools.
- All eight mandatory commerce tools were present.
- `build_meal_combo` was callable.
- `compare_best_value` was callable.
- The evaluation-token contract passed for vegetarian, Jain, eggetarian and non-vegetarian profiles.
- Safe authenticated MCP calls succeeded.
- Frontend returned HTTP 200.

No real customer orders were placed during final verification.

---

## Installation and Local Development

### Prerequisites

- Python 3.10 or later.
- Node.js and npm compatible with the frontend dependencies.
- PostgreSQL for local database-backed development.
- Git.

### Clone the Repository

```bash
git clone https://github.com/ManikandanPrabhu13/twiggy-genie.git

cd twiggy-genie
```

### Backend Setup

Create a Python virtual environment:

```bash
python -m venv .venv
```

Activate it.

**Linux / macOS:**

```bash
source .venv/bin/activate
```

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies using the backend dependency manifest:

```bash
pip install -r backend/requirements.txt
```

Configure the backend environment variables using the environment example and deployment configuration in the repository.

Start the FastAPI application using the ASGI entry point configured in the backend application.

### Frontend Setup

Open a separate terminal:

```bash
cd frontend

npm install
```

Configure the frontend environment variables using the repository's environment example.

Start the frontend development server:

```bash
npm run dev
```

Use the local URL printed by the development server to open the application.

### Running Backend Tests

From the repository root:

**Linux / macOS:**

```bash
backend/.venv/bin/python -m pytest backend/tests -q
```

**Windows PowerShell:**

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
```

### Running the Evaluation

From the repository root:

```bash
python scripts/eval_intents.py
```

Refer to the evaluation script and its configuration for any required environment variables.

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

### Evaluation Token

The evaluation endpoint supports dietary profiles including:

- `veg`
- `jain`
- `eggetarian`
- `nonveg`

Example request:

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Chennai",
  "budget": 500
}
```

The endpoint returns an authentication token for the newly created evaluation user.

The returned token can be supplied as a Bearer token when calling authenticated MCP operations.

---

## Project Structure

```text
twiggy-genie/
│
├── backend/
│   ├── app/
│   │   ├── mcp/
│   │   │   └── server.py
│   │   │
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
│
├── dataset/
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

*This is a representative structure highlighting the primary components; additional application modules, tests and configuration files are present in the repository.*

---

## Future Improvements

The following enhancements could extend Twiggy Genie's capabilities:

1. **Live LLM Evaluation** — Run full end-to-end evaluation using a configured live LLM provider and measure actual tool usage, latency and token cost.
2. **Expanded MCP Client Compatibility** — Test integrations with additional external MCP-compatible AI clients.
3. **Preference Memory** — Improve personalization using user-authorized historical ordering preferences.
4. **Advanced Order Tracking** — Provide richer order-status updates and tracking experiences.
5. **Multilingual Interaction** — Expand natural-language support for Indian languages and Hinglish.
6. **Voice Ordering** — Add speech-based food discovery and order interaction.
7. **Group Ordering** — Support shared carts and multi-user meal planning.
8. **Advanced Recommendation Engine** — Extend dish ranking using more contextual preference and value signals.

These are future development opportunities, not claims of currently implemented functionality.

---

## Acknowledgements

- **Open India AI** — For the AI Engineer · Build challenge.
- **Model Context Protocol** — For the structured AI-to-application communication standard.
- **FastAPI** — For the backend API framework.
- **Next.js** — For the web application framework.
- **PostgreSQL** — For persistent data storage.
- **Render and Vercel** — For production deployment infrastructure.

---

## Project Information

**Project:** Twiggy Genie  
**Track:** AI Engineer · Build  
**Challenge:** Open India AI  
**Author:** Manikandan Prabhu B.

**Live Application:**  
https://twiggy-genie-food-ai.vercel.app/

**GitHub Repository:**  
https://github.com/ManikandanPrabhu13/twiggy-genie

---

*Twiggy Genie — Let AI understand what users want. Let the backend enforce what the system is allowed to do.*
