from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException

from app.agent import GeminiUnavailableError, TwiggyAgent
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ToolExecutionSummary,
)

router = APIRouter(prefix="/api", tags=["chat"])

_default_agent = TwiggyAgent()


def get_agent() -> TwiggyAgent:
    return _default_agent


async def chat_user_id(x_user_id: int = Header(default=1, ge=1)) -> int:
    """Temporary identity header matching the commerce route boundary."""
    return x_user_id


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    user_id: int = Depends(chat_user_id),
    agent: TwiggyAgent = Depends(get_agent),
) -> ChatResponse:
    try:
        result = await agent.handle_message(
            user_id=user_id,
            message=body.message,
            conversation_id=body.conversation_id,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except GeminiUnavailableError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc

    return ChatResponse(
        conversation_id=result.conversation_id,
        reply=result.reply,
        tool_calls=[
            ToolExecutionSummary(
                name=entry["name"],
                args=entry["args"],
                ok=bool((entry.get("result") or {}).get("ok")),
            )
            for entry in result.tool_calls
        ],
        warnings=result.warnings,
        pending_checkout=result.pending_checkout,
        active_cart_id=result.active_cart_id,
        clarification_needed=result.clarification_needed,
    )


@router.get("/chat/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    user_id: int = Depends(chat_user_id),
    agent: TwiggyAgent = Depends(get_agent),
) -> ConversationDetailResponse:
    try:
        state = agent.store.get(conversation_id, user_id=user_id)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    if state is None:
        raise HTTPException(404, "Conversation not found")
    return ConversationDetailResponse(**state.to_summary_dict())


@router.delete("/chat/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user_id: int = Depends(chat_user_id),
    agent: TwiggyAgent = Depends(get_agent),
) -> dict[str, bool]:
    try:
        deleted = agent.store.delete(conversation_id, user_id=user_id)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    if not deleted:
        raise HTTPException(404, "Conversation not found")
    return {"deleted": True}
