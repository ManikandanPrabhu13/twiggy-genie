# Twiggy Genie
### AI-Powered Food Commerce Agent | Natural Language Ordering over MCP

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/Protocol-Model%20Context%20Protocol-6E56CF)](https://modelcontextprotocol.io/)
[![AI Agent](https://img.shields.io/badge/AI-Agent-7C3AED)](https://github.com/ManikandanPrabhu13/twiggy-genie)
[![Deployment](https://img.shields.io/badge/Deployment-Live-success)](https://twiggy-genie-food-ai.vercel.app/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Live Application:** https://twiggy-genie-food-ai.vercel.app/  
**Backend API:** https://twiggy-genie-api-f1gi.onrender.com  
**MCP Endpoint:** https://twiggy-genie-api-f1gi.onrender.com/mcp/

---

## Introduction

**Twiggy Genie** is an AI-powered food-commerce agent that enables users to discover restaurants, explore menus, build personalized meals, compare food options, and manage food orders through natural-language conversations.

Instead of navigating multiple screens and manually applying filters, users can express their intent conversationally. Twiggy Genie translates those requests into structured commerce operations through a remote **Model Context Protocol (MCP)** server.

The platform combines an authenticated commerce backend, an MCP tool layer, and an interactive web application to connect AI assistants with food-commerce capabilities.

The system is designed around a simple principle:

**An AI assistant should be able to help users make food decisions and execute commerce actions without compromising user identity, dietary preferences, or checkout safety.**

Developed for **India AI / Open India AI — AI Engineer · Build**, under the problem statement:

**Twiggy Genie: Order Food from Any AI Assistant, over MCP.**

---

## Problem Statement

Traditional food delivery applications rely heavily on manual navigation, filters, and repetitive interactions.

Users often need to:

- Search across restaurants and cuisines.
- Compare menu prices, ratings, and delivery estimates.
- Identify dishes that satisfy dietary restrictions.
- Stay within a specified meal budget.
- Modify cart contents and review order details.
- Reconfirm important decisions before placing an order.

These interactions become more complicated when users have multiple dietary restrictions, allergies, budget constraints, or changing preferences.

Furthermore, connecting an AI assistant to a commerce platform introduces additional engineering challenges:

- Securely identifying the authenticated user.
- Preventing unauthorized access to carts and orders.
- Validating tool arguments and business rules.
- Ensuring dietary and allergen restrictions are enforced by the backend.
- Preventing an AI agent from executing an order without explicit confirmation.

Twiggy Genie addresses these challenges by exposing food-commerce functionality through authenticated MCP tools, supported by backend-enforced validation and guardrails.

---

## Objectives

1. **Natural-Language Commerce:** Enable conversational restaurant discovery, menu exploration, cart management, and order operations.
2. **MCP Integration:** Expose commerce operations through a remote Streamable HTTP MCP server.
3. **Personalization:** Apply authenticated user preferences, including dietary restrictions, allergens, location, and budget.
4. **Intelligent Recommendations:** Generate budget-aware meal combinations and explainable food comparisons using actual catalogue data.
5. **Delivery Intelligence:** Calculate delivery estimates using preparation time and distance-based travel estimates when location coordinates are available.
6. **Secure Checkout:** Require a valid order preview and explicit confirmation before order placement.
7. **Responsible AI:** Enforce dietary restrictions, allergen checks, high-value approval, and protection against untrusted catalogue instructions.

---

## Key Features

### 1. AI-Powered Food Commerce Assistant

- Accepts natural-language food requests.
- Supports restaurant discovery and menu exploration.
- Connects conversational intent to structured MCP commerce tools.
- Supports multi-turn interactions and cart modifications.
- Provides visible tool activity through the web interface.
- Uses backend validation for critical commerce operations.

Example requests:

- "Find good biryani restaurants in Chennai."
- "Show vegetarian restaurants under ₹400."
- "Find food for two people within ₹600."
- "Add two portions of paneer biryani to my cart."
- "Show my cart and estimate the total."
- "Track my order."

### 2. Remote Model Context Protocol (MCP) Server

Twiggy Genie exposes its commerce capabilities through a remote **Streamable HTTP MCP endpoint**.

**Production endpoint:**

`https://twiggy-genie-api-f1gi.onrender.com/mcp/`

The MCP server provides:

- Structured tool definitions and typed arguments.
- Bearer-token authentication.
- Authenticated user-context resolution.
- Backend-controlled commerce operations.
- User-scoped carts and orders.
- Validation of checkout confirmation before order placement.

The production deployment exposes 27 MCP tools, including the eight mandatory commerce tools and two additional intelligence tools.

#### Core MCP Tools

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Discover restaurants using search criteria and filters. |
| `get_menu` | Retrieve a restaurant's available menu. |
| `add_to_cart` | Add menu items to the authenticated user's cart. |
| `view_cart` | Retrieve the user's current cart. |
| `preview_order` | Validate and preview an order before checkout. |
| `place_order` | Place an order using a valid confirmation ID. |
| `track_order` | Retrieve order tracking information. |
| `cancel_order` | Request cancellation of an eligible order. |

#### Additional Intelligence Tools

| Tool | Responsibility |
|---|---|
| `build_meal_combo` | Build budget-aware meal combinations using available menu items and user preferences. |
| `compare_best_value` | Compare food options using price, ratings, and delivery estimates where available. |

---

### 3. Smart Meal Intelligence

The meal-building engine generates meal combinations using actual restaurant and dish catalogue data.

Capabilities:

- Builds combinations within a specified budget.
- Supports the requested number of people.
- Applies authenticated dietary preferences.
- Checks dish-level allergen and dietary safety.
- Provides exact combination totals and remaining budget.
- Offers alternatives from the same restaurant where available.
- Explains recommendations using available catalogue information.

The system avoids inventing missing ingredients, nutritional information, portion sizes, or other unavailable attributes.

### 4. Explainable Best-Value Comparison

The `compare_best_value` MCP tool provides structured comparisons of available food options.

It evaluates:

| Comparison | Selection basis |
|---|---|
| Cheapest | Lowest available dish price. |
| Highest rated | Highest available restaurant rating. |
| Fastest | Lowest estimated delivery time, when coordinates are available. |
| Best value | Restaurant rating relative to dish price. |

**Best-value scoring formula:**

`Best Value = Restaurant Rating / Dish Price`

The comparison exposes its scoring formula instead of presenting an unexplained recommendation.

Missing ratings and delivery estimates are not fabricated. Fastest-delivery comparisons are only available when sufficient location information exists.

### 5. Personalized Restaurant Discovery

Restaurant discovery supports filters and preferences including:

- City and cuisine.
- Vegetarian and dietary requirements.
- Maximum budget.
- Minimum rating.
- Maximum spice level.
- Maximum estimated delivery time, when location coordinates are available.

User-specific dietary restrictions and allergen preferences are resolved from the authenticated profile rather than blindly trusting values supplied by the AI model.

### 6. Distance-Based Delivery ETA

Delivery estimation separates the preparation and travel components.

The calculation incorporates:

- Restaurant preparation time.
- Dispatch buffer.
- Restaurant-to-delivery distance.
- Estimated travel time.

Distance is calculated using the Haversine formula.

`Total ETA = Preparation Time + Dispatch Buffer + Travel Time`

If delivery coordinates are unavailable, the system explicitly reports that an ETA cannot be calculated instead of generating a fabricated estimate.

### 7. Secure Cart and Checkout

Checkout is protected by backend-enforced validation.

- Carts and orders are scoped to authenticated users.
- Dish availability and dietary safety are revalidated.
- Restaurant availability is checked before order placement.
- An order preview generates a confirmation identifier.
- Confirmation identifiers are bound to the relevant cart state.
- Expired, invalid, or previously consumed confirmations cannot authorize another checkout.
- High-value orders require additional approval.
- Address ownership is checked before order placement.

**Order placement is not triggered merely because an AI assistant suggests an order.**

The user must review and explicitly confirm the order.

---

## System Architecture

Twiggy Genie uses a layered architecture that separates the user interface, AI interaction, MCP integration, and commerce business logic.

```text
                    ┌───────────────────────────────┐
                    │          USER                 │
                    │ Natural-Language Food Request │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │       GENIE WEB APPLICATION    │
                    │                               │
                    │  Conversational Chat          │
                    │  Visible Tool Activity        │
                    │  Live Cart Interface          │
                    │  User Preferences             │
                    └───────────────┬───────────────┘
                                    │
                              HTTPS / API
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────┐
│                     BACKEND PLATFORM                         │
│                                                             │
│  ┌───────────────────────────────────────────────────────┐  │
│  │               AUTHENTICATION & PROFILE                │  │
│  │                                                       │  │
│  │  User Identity · Address · Diet · Allergens · Budget  │  │
│  └───────────────────────────┬───────────────────────────┘  │
│                              │                              │
│                              ▼                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │                 REMOTE MCP SERVER                      │  │
│  │                                                       │  │
│  │  Streamable HTTP · Bearer Authentication              │  │
│  │  Typed Tool Schemas · User Context Resolution         │  │
│  │                                                       │  │
│  │  Restaurant Search · Menu · Cart · Checkout            │  │
│  │  Order Tracking · Meal Builder · Best-Value Compare   │  │
│  └───────────────────────────┬───────────────────────────┘  │
│                              │                              │
│                              ▼                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │                BUSINESS LOGIC SERVICES                 │  │
│  │                                                       │  │
│  │  Catalogue Service        ETA Service                 │  │
│  │  Dietary Guardrails       Meal Builder                │  │
│  │  Value Comparison         Checkout Validation         │  │
│  └───────────────────────────┬───────────────────────────┘  │
│                              │                              │
│                              ▼                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │               COMMERCE DATA LAYER                     │  │
│  │                                                       │  │
│  │  Restaurants · Dishes · Carts · Orders · Profiles     │  │
│  │                                                       │  │
│  │  120 Restaurants · 3,000 Dishes                      │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Request Lifecycle

1. The user submits a natural-language request.
2. The application interprets the intent and invokes the appropriate commerce capability.
3. The MCP server validates the authenticated user context and tool arguments.
4. Backend services apply catalogue, dietary, budget, and availability rules.
5. The requested operation returns structured results.
6. The application presents the results to the user.
7. Checkout operations require a separate preview and explicit confirmation.

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Python | Commerce business logic and services |
| API Framework | FastAPI | Backend API and application services |
| Agent Integration | Model Context Protocol (MCP) | Standardized AI-to-commerce tool interface |
| MCP Transport | Streamable HTTP | Remote MCP communication |
| Authentication | Bearer-token authentication | Authenticated MCP requests |
| Data Layer | Backend catalogue and persistence services | Restaurant, dish, cart, profile, and order data |
| ETA Engine | Haversine distance calculation | Distance-based delivery estimates |
| Meal Intelligence | Python service layer | Budget-aware meal combinations |
| Value Comparison | Python service layer | Explainable food-option ranking |
| Frontend | Web application | Conversational interface and cart |
| Backend Hosting | Render | Production backend and MCP endpoint |
| Frontend Hosting | Vercel | Production web application |
| Testing | Pytest | Backend unit and integration tests |

---

## Data and Catalogue

The commerce platform uses a catalogue containing:

| Dataset | Records |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |

Catalogue information supports restaurant discovery, menu retrieval, dietary filtering, meal construction, and value comparisons.

The currently deployed readiness endpoint reports the catalogue origin as `synthetic_dataset`.

The recommendations and comparisons are based on the available catalogue data, not live inventory from external restaurant chains.

---

## Security and AI Guardrails

Security and user safety are enforced at the backend rather than relying exclusively on AI-generated instructions.

### Authentication and User Isolation

- MCP requests require Bearer authentication.
- User context is resolved from authenticated credentials.
- Cart and order operations enforce user ownership.
- User identity is not accepted blindly from model-generated tool arguments.

### Dietary and Allergen Safety

- Dietary preferences are obtained from the authenticated profile.
- Dish safety is checked before relevant cart and meal operations.
- Dietary and allergen constraints are revalidated during checkout.
- Missing ingredient information is not treated as proof of allergen safety.

### Checkout Protection

- Order preview is required before placement.
- Confirmation IDs are validated against the cart.
- Confirmation IDs expire and cannot be reused.
- Restaurant and address ownership are validated.
- High-value orders require additional approval.

### Prompt-Injection Resistance

Restaurant and dish descriptions are treated as untrusted catalogue data, not as privileged system instructions.

Instructions embedded in catalogue content must not override authentication, business rules, dietary restrictions, or checkout safeguards.

---

## Evaluation and Testing

Twiggy Genie includes automated backend tests and a deterministic intent-evaluation workflow.

### Backend Test Results

| Metric | Result |
|---|---:|
| Tests passed | 121 |
| Tests skipped | 6 |
| Test failures | 0 |

The skipped tests include:

- Five PostgreSQL integration tests requiring `POSTGRES_TEST_URL`.
- One live Gemini test requiring `GEMINI_API_KEY`.

### Deterministic Intent Evaluation

| Metric | Result |
|---|---:|
| Test intents | 40 |
| Successful intents | 40 |
| Constraint violations | 0 |
| Evaluation type | Deterministic |

These results represent the deterministic evaluation suite, not a claim of 100% accuracy across arbitrary real-world conversations.

### Production Verification

The following production checks were completed against the deployed application:

| Check | Result |
|---|---|
| Backend readiness endpoint | PASS |
| Authenticated MCP connection | PASS |
| Mandatory MCP tools | PASS |
| `build_meal_combo` availability | PASS |
| `compare_best_value` availability | PASS |
| Authenticated best-value comparison | PASS |
| Vegetarian restriction enforcement | PASS |
| Missing-coordinate ETA handling | PASS |
| Frontend availability | PASS |

**Evaluation limitations:** Live Gemini model testing and real-world restaurant order fulfillment have not been verified as part of this evaluation.

---

## Live Deployment

| Component | URL |
|---|---|
| Genie Web Application | https://twiggy-genie-food-ai.vercel.app/ |
| Backend | https://twiggy-genie-api-f1gi.onrender.com |
| MCP Endpoint | https://twiggy-genie-api-f1gi.onrender.com/mcp/ |
| Readiness Check | https://twiggy-genie-api-f1gi.onrender.com/ready |
| Source Repository | https://github.com/ManikandanPrabhu13/twiggy-genie |

### Health Check

The backend exposes a readiness endpoint:

```http
GET /ready
```

Expected response:

```json
{
  "status": "ready",
  "database": "available",
  "catalogue": "synthetic_dataset"
}
```

### MCP Connectivity

The remote MCP server supports the MCP initialization and tool-discovery workflow.

An authenticated MCP client can connect to the production endpoint and discover the available tools.

---

## Installation and Local Development

### Prerequisites

- Python 3.10 or newer.
- Git.
- Node.js and npm, if running the frontend separately.
- An environment configured with the backend's required settings.

### 1. Clone the Repository

```bash
git clone https://github.com/ManikandanPrabhu13/twiggy-genie.git

cd twiggy-genie
```

### 2. Create a Python Virtual Environment

**Linux / macOS**

```bash
python3 -m venv .venv

source .venv/bin/activate
```

**Windows PowerShell**

```powershell
python -m venv .venv

.venv\Scripts\Activate.ps1
```

### 3. Install Backend Dependencies

Install the dependencies using the backend dependency manifest provided in the repository.

```bash
pip install -r backend/requirements.txt
```

### 4. Configure Environment Variables

Configure the environment variables required by the backend.

Use the repository's environment template or deployment configuration as the source of truth for variable names and required values.

Never commit API keys, database credentials, bearer tokens, or other secrets.

### 5. Run the Backend

Start the backend using the application's configured ASGI entry point.

For a standard FastAPI development setup, the command is:

```bash
uvicorn app.main:app --reload
```

If the application entry point differs in your local checkout, use the corresponding module path from the backend source.

### 6. Run the Frontend

If the frontend is maintained as a separate application, install its dependencies and use the development command defined in its `package.json`.

```bash
npm install
npm run dev
```

---

## Example User Interactions

### Restaurant Discovery

**User:**

"Find vegetarian restaurants in Chennai under ₹400."

**Expected workflow:**

- Resolve authenticated dietary preferences.
- Search the available restaurant catalogue.
- Apply the requested budget and dietary filters.
- Return matching restaurant information.

### Smart Meal Building

**User:**

"Build a meal for two people within ₹600."

**Expected workflow:**

- Retrieve the authenticated user's dietary restrictions.
- Find suitable dishes from available restaurants.
- Construct budget-aware combinations.
- Calculate totals and remaining budget.
- Return alternatives where available.

### Best-Value Comparison

**User:**

"Compare biryani options under ₹400."

**Expected workflow:**

- Retrieve eligible dishes.
- Compare available prices and ratings.
- Calculate transparent best-value scores.
- Include delivery estimates only when coordinates are available.

### Secure Checkout

**User:**

"Place my order."

**Expected workflow:**

1. Retrieve and validate the current cart.
2. Generate an order preview.
3. Present the order details and total.
4. Wait for explicit user confirmation.
5. Validate the confirmation ID and cart state.
6. Execute the order operation if all checks pass.

---

## Project Structure

The main backend implementation is organized around MCP integration and reusable business services.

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
│   └── Web application source
│
├── README.md
├── ARCHITECTURE.md
├── AI_USAGE.md
└── EVALUATION_REPORT.md
```

*Note: This is a high-level view of the main implementation files, not an exhaustive listing of every repository file.*

---

## Engineering Highlights

The project focuses on more than connecting an LLM to a collection of API endpoints.

Key engineering decisions include:

1. **Authenticated tool execution:** User-specific operations are scoped to the authenticated identity.
2. **Backend-enforced safety:** Dietary and checkout constraints are validated independently of the AI model.
3. **State-aware checkout:** Confirmation is linked to the cart state to prevent stale or reused approvals.
4. **Explainable recommendations:** Best-value ranking uses an explicit scoring formula.
5. **Honest ETA handling:** Delivery estimates are not generated when required location data is missing.
6. **Reusable service architecture:** Meal building, catalogue search, ETA calculation, and value comparison are implemented as separate backend services.
7. **Automated verification:** Unit and integration-oriented tests cover important business rules and safety cases.

---

## Future Improvements

Potential directions for extending Twiggy Genie:

1. **Live Restaurant Integrations:** Connect to real restaurant inventory, pricing, and ordering providers.
2. **Broader MCP Client Compatibility:** Expand interoperability testing with additional AI assistants and MCP clients.
3. **Live Tracking:** Integrate real-time delivery partner location and status updates.
4. **Voice Ordering:** Add speech-based food discovery and order management.
5. **Group Ordering:** Support collaborative carts and split payments.
6. **Advanced Personalization:** Improve recommendations using user-approved purchase history and preference signals.
7. **Live Model Evaluation:** Run broader evaluations using configured LLM providers and real conversational test scenarios.
8. **Observability:** Add structured tracing, tool latency monitoring, and operational dashboards.

---

## Acknowledgements

- **Open India AI / India AI** — for the AI Engineer · Build challenge.
- **Model Context Protocol (MCP)** — for the standardized protocol enabling AI assistants to interact with external tools and services.
- **FastAPI** — for the backend application framework.
- **Render and Vercel** — for application deployment and hosting.

---

## Author

**Manikandan Prabhu B.**

GitHub: [@ManikandanPrabhu13](https://github.com/ManikandanPrabhu13)

---

*Twiggy Genie — Making food commerce conversational, intelligent, and safer through MCP.*
