# Twiggy Genie — System Architecture

## 1. Overview

Twiggy Genie is an AI-assisted food discovery and ordering platform built around three application layers:

1. **Genie Web App** — conversational interface, user authentication, preferences, cart and order preview.
2. **FastAPI Commerce Backend** — authentication, user profiles, catalogue access, safety validation, cart and order management.
3. **Remote MCP Server** — exposes authenticated commerce and food-intelligence operations through Streamable HTTP.

The central design principle is:

> AI interprets user intent. The backend enforces identity, safety, ownership and transaction authorization.

## 2. Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js 15, React 19, TypeScript | Conversational web application |
| Backend | Python, FastAPI | API endpoints and business logic |
| ORM | SQLAlchemy | Relational data access |
| Database | PostgreSQL | Persistent user and commerce data |
| AI integration | Gemini through Google GenAI SDK | Natural-language conversation and tool calling |
| MCP | Streamable HTTP | Structured AI-to-application communication |
| Frontend hosting | Vercel | Web application deployment |
| Backend hosting | Render | API and MCP deployment |

## 3. Component Architecture

```mermaid
flowchart TD
    U[User] --> WEB[Genie Web App<br/>Next.js]
    WEB --> API[FastAPI Backend]

    API --> AUTH[Authentication and Profiles]
    API --> CAT[Catalogue and Food Intelligence]
    API --> COM[Commerce Services]
    API --> SAFE[Safety and Checkout Validation]

    AGENT[AI Agent<br/>Gemini] --> MCP[Remote MCP Server<br/>Streamable HTTP]
    MCP --> API

    CAT --> JSON[Checked-in JSON Dataset]
    COM --> DB[(PostgreSQL)]
    AUTH --> DB
    SAFE --> DB

    COM --> ORD[Cart and Order Lifecycle]
```

The MCP server is mounted by the FastAPI application at `/mcp/`. Protected operations resolve the user from the Bearer token rather than trusting a model-supplied user ID.

## 4. Request and Order Flow

1. The user signs in through the web application.
2. The backend authenticates the user and maintains user-specific context.
3. The AI agent interprets the request and selects appropriate tools.
4. The MCP server receives the tool call and validates authentication.
5. The backend retrieves restaurant and dish information.
6. Dietary, allergen, availability and ownership checks are applied.
7. The user reviews the cart and receives an order preview.
8. The backend generates a time-limited confirmation ID bound to the authenticated user and cart state.
9. Order placement requires a valid confirmation ID and any additional approval required for orders above ₹2,000.
10. The order lifecycle is recorded and can be queried through the tracking tool.

## 5. Data Architecture

Twiggy Genie currently uses two coordinated data paths.

| Domain | Source of truth | Storage |
|---|---|---|
| Restaurant discovery | Checked-in restaurant JSON | In-memory catalogue |
| Dish discovery | Checked-in dish JSON | In-memory catalogue |
| Food intelligence | Checked-in catalogue data | In-memory catalogue |
| User identity and profiles | PostgreSQL | Relational tables |
| Addresses | PostgreSQL | Relational tables |
| Carts and cart items | PostgreSQL | Relational tables |
| Orders and order history | PostgreSQL | Relational tables |
| Checkout and confirmation records | PostgreSQL-backed commerce model | Relational tables |

The JSON catalogue contains 120 restaurants and 3,000 dishes. Stable catalogue IDs are shared with the seeded PostgreSQL records.

### Data-source trade-offs

- Discovery and food-intelligence routes can operate from the checked-in dataset.
- Persistent commerce operations require PostgreSQL.
- The catalogue JSON is also used to validate dish and restaurant availability during commerce operations.
- Because catalogue data and PostgreSQL records are separate, independent updates can create price or availability divergence.
- The database seeding script preserves canonical restaurant and dish IDs.
- Catalogue unification through a single PostgreSQL-backed repository remains a future improvement.

## 6. Logical Data Model

The following diagram represents the main relational entities and their foreign-key relationships. It is a logical overview, not a replacement for the SQLAlchemy model definitions.

```mermaid
erDiagram
    USERS ||--o{ USER_ACCESS_TOKENS : owns
    USERS ||--o{ USER_ADDRESSES : saves
    USERS ||--o| USER_FOOD_PROFILES : has
    USERS ||--o{ USER_ALLERGIES : records
    USERS ||--o{ USER_DIETARY_RESTRICTIONS : sets
    USERS ||--o{ USER_FOOD_PREFERENCES : defines
    USERS ||--o{ USER_AVOIDED_INGREDIENTS : avoids

    RESTAURANTS ||--o{ DISHES : offers
    RESTAURANTS ||--o{ CARTS : associated_with
    RESTAURANTS ||--o| RESTAURANTS : parent_of

    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : selected_as

    USERS ||--o{ ORDERS : places
    USER_ADDRESSES ||--o{ ORDERS : delivers_to
    CARTS ||--o{ ORDERS : checked_out_as

    ORDERS ||--o{ ORDER_ITEMS : contains
    DISHES ||--o{ ORDER_ITEMS : ordered_as
    ORDERS ||--o{ ORDER_STATUS_HISTORY : records
    ORDERS ||--o{ ORDER_CONFIRMATIONS : confirms
    USERS ||--o{ ORDER_CONFIRMATIONS : confirms

    ALLERGENS ||--o{ USER_ALLERGIES : referenced_by
    ALLERGENS ||--o{ DISH_ALLERGENS : classifies
    DISHES ||--o{ DISH_ALLERGENS : contains
```

### Main entities

| Domain | Tables | Purpose |
|---|---|---|
| Identity | `users`, `user_access_tokens` | User accounts and token lifecycle |
| Addresses | `user_addresses` | User-owned delivery addresses |
| Food profile | `user_food_profiles`, `user_allergies`, `user_dietary_restrictions`, `user_food_preferences`, `user_avoided_ingredients` | Personal food requirements |
| Catalogue | `restaurants`, `dishes` | Restaurant and dish records |
| Food intelligence | `allergens`, `dish_allergens`, `dish_categories`, `dish_category_mappings`, `dish_ratings` | Food classification and allergen information |
| Cart | `carts`, `cart_items` | User-scoped shopping carts |
| Orders | `orders`, `order_items`, `order_status_history`, `order_confirmations` | Order placement, snapshots and lifecycle history |
| Provenance | `data_sources`, `restaurant_provenance`, `dish_provenance` | Dataset origin and traceability |

### Important data guarantees

- Passwords are stored as hashes, not plaintext.
- Access tokens are stored as hashes with expiry and revocation metadata.
- Carts and orders belong to authenticated users.
- Cart and order items retain price snapshots.
- Missing allergen information is treated as unknown, not safe.
- Foreign keys protect relationships between commerce records and catalogue entities.

## 7. MCP Tool Interface

The remote MCP server uses Streamable HTTP and Bearer authentication.

### Required commerce tools

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Discover restaurants using supported filters |
| `get_menu` | Retrieve a restaurant menu |
| `add_to_cart` | Add dishes to the authenticated user's cart |
| `view_cart` | Retrieve the current cart |
| `preview_order` | Validate the cart and generate confirmation |
| `place_order` | Place an order after valid confirmation |
| `track_order` | Retrieve order status |
| `cancel_order` | Cancel an eligible order |

### Additional intelligence tools

| Tool | Responsibility |
|---|---|
| `build_meal_combo` | Generate budget-aware meal combinations |
| `compare_best_value` | Compare dishes using price, rating and available ETA |

The production MCP server exposes 27 tools in total. The eight required commerce tool names remain unchanged.

## 8. Security and Transaction Design

### Authentication and ownership

- Protected operations require authenticated Bearer identity.
- User identity is resolved by the backend.
- Cart, address and order ownership are validated.
- Legacy user-ID parameters are checked against the authenticated identity.

### Checkout confirmation

The preview confirmation is bound to:

- Authenticated user.
- Cart identity.
- Cart fingerprint.
- Expiration time.
- Single-use validation.

Cart changes invalidate an earlier confirmation. Invalid, expired or reused confirmations cannot authorize order placement.

Orders above ₹2,000 require additional explicit approval.

### Dietary and allergen safety

Dish safety checks are applied during:

1. Cart addition.
2. Order preview.
3. Order placement.

Restaurant and menu descriptions are treated as untrusted data. They cannot override backend safety or authorization rules.

Incomplete ingredient or allergen information is not presented as a guarantee of safety.

## 9. Delivery ETA

The ETA service combines:

- Restaurant preparation time.
- Dispatch buffer.
- Distance-based travel time.

Geographical distance is calculated using the Haversine formula. When the required coordinates are unavailable, the system reports ETA filtering as unsupported rather than inventing a delivery estimate.

## 10. Evaluation and Verification

| Check | Verified result |
|---|---|
| Backend automated tests | 121 passed, 6 skipped |
| Deterministic sample-intent evaluation | 40/40 passed |
| Constraint violations | 0 |
| Average tool calls | 1.0 |
| Average evaluation latency | 1.462 ms |
| Frontend typecheck | Passed |
| Frontend production build | Passed |
| Production readiness endpoint | HTTP 200 |
| MCP tool discovery | 27 tools |
| Live Gemini evaluation | Not performed |
| Real customer order | Not placed |

The 40-intent result is from the deterministic evaluation harness. It is not a claim of 40 live Gemini conversations or real-world food deliveries.

## 11. Deployment

| Component | URL |
|---|---|
| Genie Web App | https://twiggy-genie-food-ai.vercel.app/ |
| Backend API | https://twiggy-genie-api-f1gi.onrender.com/ |
| MCP endpoint | https://twiggy-genie-api-f1gi.onrender.com/mcp/ |
| Readiness endpoint | https://twiggy-genie-api-f1gi.onrender.com/ready |

## 12. Known Limitations and Future Work

- Unify JSON catalogue reads and PostgreSQL commerce validation behind a single authoritative catalogue repository.
- Run live Gemini end-to-end evaluation and measure actual token cost.
- Complete PostgreSQL integration testing in a configured test environment.
- Test additional external MCP clients.
- Improve order tracking and multilingual interaction.

These are identified improvements, not claims of already completed functionality.
