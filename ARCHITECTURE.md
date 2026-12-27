# Twiggy Genie — Architecture

## Overview
AI-assisted food discovery and commerce through a web application and remote MCP interface.

## Components
- Frontend: Next.js 15, React 19, TypeScript, Tailwind CSS.
- Backend: FastAPI, SQLAlchemy, Alembic, PostgreSQL, asyncpg.
- AI: Gemini integration.
- MCP: Remote Streamable HTTP server with bearer authentication.
- Catalogue: Checked-in synthetic JSON datasets.

## Commerce flow
1. Client authenticates using a bearer token.
2. Backend resolves the authenticated user.
3. Discovery and menu requests read the JSON catalogue.
4. Cart and order operations use PostgreSQL.
5. Dietary and allergen policies are checked.
6. preview_order creates an expiring confirmation bound to user and cart state.
7. place_order requires valid confirmation and explicit approval.
8. Tracking and cancellation enforce order ownership.

## Required MCP tools
- search_restaurants
- get_menu
- add_to_cart
- view_cart
- preview_order
- place_order
- track_order
- cancel_order

Production MCP endpoint:
https://twiggy-genie-api-f1gi.onrender.com/mcp/

## Data architecture
Discovery and food intelligence use checked-in JSON datasets. Persistent commerce uses PostgreSQL. The JSON catalogue is also used for pricing and availability validation, so independent changes can cause data divergence.

See docs/data_source_architecture.md for details. Planned catalogue unification is not yet implemented.

## Security
- Bearer authentication and server-derived user identity.
- Per-user commerce ownership checks.
- Dietary and allergen enforcement.
- Unknown allergen information is not considered safe.
- Catalogue descriptions are untrusted input.
- Expiring order confirmations bound to user and cart state.
- Cart mutations invalidate previous confirmations.
- Orders above ₹2,000 require separate explicit approval.

## Deployment
Frontend: https://twiggy-genie-food-ai.vercel.app/
Backend: https://twiggy-genie-api-f1gi.onrender.com
Database: Managed PostgreSQL.
