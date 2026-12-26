"""MCP HTTP Bearer TokenVerifier and trusted server-side user context."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier

from app.core import database as db
from app.core.auth import UserProfile, eval_user_store, verify_bearer_token
from app.core.config import settings
from app.core.persistence import SQLAlchemyUserProfileStore
from app.policies import PolicyViolation

# Server-side trusted context override for in-process callers (e.g., TwiggyAgent
# or unit tests calling MCPServer.call_tool directly without an HTTP layer).
# Never populated from tool arguments.
_in_process_user_id: ContextVar[int | None] = ContextVar(
    "twiggy_mcp_in_process_user_id", default=None
)


@contextmanager
def authenticated_user_context(user_id: int) -> Iterator[None]:
    """Bind a verified user_id for the duration of an in-process MCP tool call."""
    token = _in_process_user_id.set(user_id)
    try:
        yield
    finally:
        _in_process_user_id.reset(token)


class TwiggyTokenVerifier(TokenVerifier):
    """Verifies Twiggy Genie HMAC-SHA256 bearer tokens and rejects unknown users."""

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            user_id = verify_bearer_token(token)
        except ValueError:
            return None
        if db._session_factory is not None:
            async with db._session_factory() as session:
                profile = await SQLAlchemyUserProfileStore(session).get(user_id)
        elif settings.app_env.strip().lower() == "production":
            return None
        else:
            profile = eval_user_store.get(user_id)
        if profile is None:
            return None
        return AccessToken(
            token=token,
            client_id=str(user_id),
            scopes=["commerce"],
            subject=str(user_id),
            claims={"user_id": user_id},
        )


def _extract_verified_user_id() -> int:
    """Extract verified user_id strictly from server-side auth context."""
    user_id: int | None = None
    access_token = get_access_token()
    if access_token is not None:
        claim_uid = (access_token.claims or {}).get("user_id")
        if isinstance(claim_uid, int) and not isinstance(claim_uid, bool) and claim_uid >= 1:
            user_id = claim_uid
        elif access_token.subject and access_token.subject.isdigit():
            user_id = int(access_token.subject)
    if user_id is None:
        user_id = _in_process_user_id.get()
    if user_id is None:
        raise PolicyViolation(
            "Authentication required. Supply a valid Authorization: Bearer <token> header.",
            code="unauthenticated",
            status_code=401,
        )
    return user_id


def resolve_authenticated_user() -> tuple[int, UserProfile]:
    """Return (user_id, UserProfile) synchronously (dev/in-memory only)."""
    user_id = _extract_verified_user_id()
    if settings.app_env.strip().lower() == "production":
        raise PolicyViolation(
            "Persistent user resolution is required in production.",
            code="service_unavailable",
            status_code=503,
        )
    profile = eval_user_store.get(user_id)
    if profile is None:
        raise PolicyViolation(
            "Authenticated user profile not found.",
            code="unknown_user",
            status_code=401,
        )
    return user_id, profile


async def resolve_authenticated_user_async() -> tuple[int, UserProfile]:
    """Return (user_id, UserProfile) from PostgreSQL when configured; fail closed in prod."""
    user_id = _extract_verified_user_id()
    if db._session_factory is not None:
        async with db._session_factory() as session:
            profile = await SQLAlchemyUserProfileStore(session).get(user_id)
    elif settings.app_env.strip().lower() == "production":
        raise PolicyViolation(
            "Persistent user storage is unavailable: DATABASE_URL is required in production.",
            code="service_unavailable",
            status_code=503,
        )
    else:
        profile = eval_user_store.get(user_id)
    if profile is None:
        raise PolicyViolation(
            "Authenticated user profile not found.",
            code="unknown_user",
            status_code=401,
        )
    return user_id, profile
