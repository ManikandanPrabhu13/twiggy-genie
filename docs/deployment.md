# Twiggy Genie — Deployment & Database Guide

## Required Environment Variables

| Variable | Local Default | Production Requirement |
|---|---|---|
| `APP_ENV` | `development` | Set to `production` |
| `SECRET_KEY` | Dev placeholder | **Required**: non-default, ≥ 32 chars |
| `DATABASE_URL` | `""` (disabled) | **Required**: `postgresql+asyncpg://...` |
| `GEMINI_API_KEY` | `""` (chat returns `503`) | Required for live AI chat |
| `MCP_ISSUER_URL` | `http://localhost:8000` | Public backend origin |
| `MCP_RESOURCE_SERVER_URL` | `http://localhost:8000/mcp` | Public `/mcp` endpoint URL |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed frontend origins |

## Fresh Database Initialization

```bash
export DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@HOST:5432/DBNAME"
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
backend/.venv/bin/python scripts/seed_database.py
```

## Upgrading an Existing Database

```bash
export DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@HOST:5432/DBNAME"
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
```

Latest revision: `checkout_confirmations` (parent: `initial`).

## Running Live PostgreSQL Integration Tests

```bash
export POSTGRES_TEST_URL="postgresql+asyncpg://USER:PASSWORD@HOST:5432/DBNAME"
backend/.venv/bin/pytest -v backend/tests/test_postgres_integration.py
```
