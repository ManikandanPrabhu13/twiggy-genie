# Twiggy Genie 🍽️
### AI-Powered Food Discovery & Ordering Through MCP

Twiggy Genie is an AI-powered food discovery and ordering platform built with FastAPI, PostgreSQL, Next.js and a remote Streamable HTTP MCP server exposing 8 mandatory commerce tools, plus Smart Meal Intelligence and explainable best-value comparisons.

It enforces per-user Bearer authentication, dietary and allergen guardrails, distance-based delivery ETA, and expiring single-use checkout confirmations with additional approval for orders above ₹2,000.

The implementation is verified through 121 automated tests, a 40-intent deterministic evaluation and live Render/Vercel deployments.

---

## 🚀 Overview

Food ordering traditionally requires users to navigate multiple screens, browse restaurant menus, compare dishes, manage carts and repeatedly verify their preferences.

Twiggy Genie explores a more conversational approach: users can discover restaurants, compare dishes, build meals and manage orders through a natural-language AI interface.

The platform combines a food-commerce backend with a remote Model Context Protocol (MCP) server, allowing compatible AI clients to interact with authenticated commerce tools.

Rather than trusting the AI model to enforce important restrictions, Twiggy Genie implements critical safety and checkout rules in the backend.

### What makes Twiggy Genie different?

- **MCP-native commerce:** Eight mandatory food-commerce tools exposed through a remote Streamable HTTP MCP server.
- **Smart Meal Intelligence:** Builds budget-aware meal combinations using actual catalogue dishes.
- **Explainable Best-Value Comparison:** Compares cheapest, highest-rated, fastest and best-value dish options where the required data is available.
- **Backend-enforced safety:** Dietary preferences, allergen restrictions, user ownership and checkout confirmation are validated by backend logic.
- **Distance-based ETA:** Uses Haversine distance and delivery-time components rather than inventing delivery estimates when coordinates are unavailable.
- **Secure checkout:** Uses expiring, single-use confirmation IDs bound to the authenticated user and cart state.

---

## ✨ Key Features

### 1. Conversational Food Discovery

Users can express food preferences in natural language and discover suitable restaurants and dishes.

The platform supports restaurant discovery using available catalogue information and filters such as:

- City
- Cuisine
- Dietary preference
- Price
- Restaurant rating
- Delivery ETA, when location coordinates are available

### 2. Smart Meal Intelligence

The `build_meal_combo` MCP tool creates meal combinations using actual available dishes from the catalogue.

It considers:

- Maximum meal budget
- City
- Number of people
- Authenticated dietary preferences
- Allergen restrictions
- Dish availability
- Actual dish prices

The service calculates the total cost and remaining budget and can provide alternatives where available.

It does not invent missing ingredients, nutrition information, portions or prices.

### 3. Explainable Best-Value Comparison

The `compare_best_value` MCP tool compares available dishes and provides distinct recommendations:

| Category | Selection basis |
|---|---|
| Cheapest | Lowest available dish price |
| Highest-rated | Highest available restaurant rating |
| Fastest | Lowest available ETA when coordinates exist |
| Best value | Restaurant rating relative to dish price |

The best-value scoring formula is:

`Restaurant rating / Dish price`

The comparison uses available catalogue data and applies authenticated dietary and allergen restrictions.

Missing ratings or delivery coordinates are handled honestly rather than replaced with invented values.

### 4. Secure Cart and Checkout

Twiggy Genie supports:

- Cart creation and viewing
- Adding dishes
- Updating and removing items
- Order previews
- Order placement
- Order tracking
- Order cancellation

Checkout is protected by backend validation.

An order cannot be placed simply because the AI assistant requests it.

The backend requires a valid confirmation ID generated through the order-preview process.

### 5. Dietary and Allergen Guardrails

The platform supports dietary preferences including:

- Vegetarian
- Non-vegetarian
- Jain
- Eggetarian

Allergen preferences are associated with the authenticated user profile.

Dish safety checks are applied during cart addition, order preview and order placement.

Where ingredient or allergen information is incomplete, the system handles the uncertainty explicitly instead of claiming that a dish is guaranteed safe.

### 6. Delivery ETA

Delivery ETA incorporates:

- Restaurant preparation time
- Dispatch buffer
- Distance-based travel time

Distance is calculated using the Haversine formula.

When delivery coordinates are unavailable, the system reports that ETA filtering cannot be supported rather than fabricating an estimate.

---

## 🧠 Architecture

Twiggy Genie consists of three primary layers.

```text
                  USER
                    |
                    v
          +--------------------+
          |   Genie Web App    |
          |     Next.js        |
          |                    |
          | Conversational UI  |
          | Cart & Preferences |
          | Order Interaction  |
          +--------------------+
                    |
                    v
          +--------------------+
          |   FastAPI Backend  |
          |                    |
          | Authentication    |
          | User Profiles      |
          | Commerce Services  |
          | Safety Validation |
          | Order Management   |
          +--------------------+
                    |
          +---------+----------+
          |                    |
          v                    v
 +------------------+  +------------------+
 | Commerce Services|  | Remote MCP Server|
 |                  |  |                  |
 | Restaurants      |  | Streamable HTTP  |
 | Menus             |  | Typed Tool Schemas|
 | Carts             |  | Bearer Auth       |
 | Orders            |  | Tool Execution    |
 | ETA               |  |                  |
 +------------------+  +------------------+
          |                    |
          +---------+----------+
                    |
                    v
          +--------------------+
          | Catalogue & Data
