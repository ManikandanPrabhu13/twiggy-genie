from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=100)


class ToolExecutionSummary(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)
    ok: bool


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    tool_calls: list[ToolExecutionSummary] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    pending_checkout: dict[str, Any] | None = None
    active_cart_id: int | None = None
    clarification_needed: bool = False


class ConversationDetailResponse(BaseModel):
    conversation_id: str
    user_id: int
    messages: list[dict[str, str]]
    hard_dietary_restrictions: dict[str, Any]
    preferences: dict[str, Any]
    last_restaurants: list[dict[str, Any]]
    last_dishes: list[dict[str, Any]]
    active_cart_id: int | None = None
    pending_checkout: dict[str, Any] | None = None
    updated_at: str
