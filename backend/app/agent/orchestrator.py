"""Conversational agent orchestrator connecting Gemini, memory, policies, and MCP."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.agent.client import GeminiClient, GeminiUnavailableError
from app.agent.intent import build_context_prompt, extract_context_updates
from app.agent.memory import ConversationState, ConversationStore
from app.core.preferences import load_authenticated_profile, resolve_preferences
from app.agent.safety import (
    SYSTEM_INSTRUCTION,
    collect_safety_warnings,
    enforce_agent_tool_policy,
    is_explicit_high_value_confirmation,
    is_explicit_order_confirmation,
)
from app.agent.tools import MCPToolBridge
from app.mcp import mcp as default_mcp
from app.policies import PolicyViolation

MAX_TOOL_ROUNDS = 4


@dataclass
class AgentResponse:
    conversation_id: str
    reply: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pending_checkout: dict[str, Any] | None = None
    active_cart_id: int | None = None
    clarification_needed: bool = False


class TwiggyAgent:
    """Orchestrates natural-language food discovery, intelligence, and safe commerce."""

    def __init__(
        self,
        *,
        gemini_client: GeminiClient | None = None,
        mcp_server: MCPServer | None = None,
        store: ConversationStore | None = None,
        max_tool_rounds: int = MAX_TOOL_ROUNDS,
    ):
        self.gemini = gemini_client or GeminiClient()
        self.tools = MCPToolBridge(mcp_server or default_mcp)
        self.store = store or ConversationStore()
        self.max_tool_rounds = max_tool_rounds

    def _update_state_from_tool(
        self, state: ConversationState, tool_name: str, result: dict[str, Any]
    ) -> None:
        if not result.get("ok"):
            return
        if tool_name == "search_restaurants":
            items = result.get("items") or []
            extracted = [
                x["item"] if isinstance(x, dict) and isinstance(x.get("item"), dict) else x
                for x in items
                if isinstance(x, dict)
            ]
            if extracted:
                state.set_last_restaurants(extracted)
        elif tool_name == "get_menu":
            items = result.get("items") or []
            extracted = [
                x["item"] if isinstance(x, dict) and isinstance(x.get("item"), dict) else x
                for x in items
                if isinstance(x, dict)
            ]
            if extracted:
                state.set_last_dishes(extracted)
        elif tool_name in ("add_to_cart", "view_cart"):
            cart = result.get("cart")
            if isinstance(cart, dict) and isinstance(cart.get("id"), int):
                state.active_cart_id = cart["id"]
                if tool_name == "add_to_cart":
                    state.invalidate_pending_checkout()
        elif tool_name == "preview_order" and isinstance(result.get("preview"), dict):
            preview = result["preview"]
            state.clear_approvals()
            state.pending_checkout = preview
            if isinstance(preview.get("cart_id"), int):
                state.active_cart_id = preview["cart_id"]
        elif tool_name in ("place_order", "cancel_order"):
            state.invalidate_pending_checkout()

    async def handle_message(
        self,
        *,
        user_id: int,
        message: str,
        conversation_id: str | None = None,
    ) -> AgentResponse:
        state = self.store.get_or_create(conversation_id, user_id=user_id)
        hints = extract_context_updates(message, state)
        state.add_message("user", message)

        # Record server-controlled approvals strictly from explicit user messages.
        if state.pending_checkout is not None:
            conf_id = state.pending_checkout.get("confirmation_id")
            fp = state.pending_checkout.get("cart_fingerprint") or ""
            total = float(state.pending_checkout.get("total", 0.0))
            if isinstance(conf_id, str) and conf_id:
                already_approved = state.approved_confirmation_id == conf_id
                if already_approved:
                    # High-value approval MUST be granted in a separate explicit message
                    # after the initial preview approval.
                    if total > 2000.0 and is_explicit_high_value_confirmation(message):
                        state.high_value_approved_confirmation_id = conf_id
                        state.high_value_approved_fingerprint = fp
                elif is_explicit_order_confirmation(message):
                    state.approved_confirmation_id = conf_id
                    state.approved_fingerprint = fp

        # If location is missing for a "nearby" query, ask immediately without fabricating.
        if hints.get("clarification_needed"):
            reply = str(hints["clarification_needed"])
            state.add_message("assistant", reply)
            return AgentResponse(
                conversation_id=state.conversation_id,
                reply=reply,
                clarification_needed=True,
                active_cart_id=state.active_cart_id,
                pending_checkout=state.pending_checkout,
            )

        if not self.gemini.is_configured:
            raise GeminiUnavailableError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in your environment.",
                code="gemini_not_configured",
                status_code=503,
            )

        gemini_tools = await self.tools.build_gemini_tools()
        profile = await load_authenticated_profile(user_id)
        resolved = resolve_preferences(profile=profile, message=message)
        context_block = (
            f"Authoritative resolved preferences:\n{resolved.to_prompt_block()}\n\n"
            f"{build_context_prompt(state, hints)}"
        )
        history_lines = [
            f"{m.role.upper()}: {m.content}" for m in state.messages[-10:]
        ]
        contents: list[Any] = [
            f"Context:\n{context_block}\n\nRecent conversation:\n" + "\n".join(history_lines)
        ]

        executed_tools: list[dict[str, Any]] = []
        final_text = ""

        for _ in range(self.max_tool_rounds):
            result = await self.gemini.generate(
                contents,
                system_instruction=SYSTEM_INSTRUCTION,
                tools=gemini_tools,
            )
            if not result.tool_calls:
                final_text = result.text
                break

            if result.model_content is not None:
                contents.append(result.model_content)
            else:
                from google.genai import types

                fc_parts = []
                for call in result.tool_calls:
                    fc_kwargs: dict[str, Any] = {"name": call.name, "args": call.args}
                    if call.call_id:
                        fc_kwargs["id"] = call.call_id
                    fc_parts.append(types.Part(function_call=types.FunctionCall(**fc_kwargs)))
                contents.append(types.Content(role="model", parts=fc_parts))

            round_records: list[dict[str, Any]] = []
            response_parts: list[Any] = []
            for call in result.tool_calls:
                try:
                    safe_args = enforce_agent_tool_policy(
                        call.name,
                        call.args,
                        user_message=message,
                        state=state,
                    )
                    tool_output = await self.tools.execute_tool(
                        call.name, safe_args, user_id=user_id
                    )
                except PolicyViolation as exc:
                    tool_output = {
                        "ok": False,
                        "error": {
                            "code": exc.code,
                            "status_code": exc.status_code,
                            "message": str(exc),
                        },
                    }
                    safe_args = dict(call.args)

                self._update_state_from_tool(state, call.name, tool_output)
                record = {"name": call.name, "args": safe_args, "result": tool_output}
                executed_tools.append(record)
                round_records.append(record)
                response_parts.append((call.name, call.call_id, tool_output))

            # Append structured Gemini FunctionResponse parts matching names and call IDs.
            from google.genai import types

            fr_parts = []
            for name, call_id, tool_output in response_parts:
                kwargs: dict[str, Any] = {"name": name, "response": tool_output}
                if call_id:
                    kwargs["id"] = call_id
                fr_parts.append(types.Part(function_response=types.FunctionResponse(**kwargs)))
            contents.append(types.Content(role="user", parts=fr_parts))
        else:
            final_text = (
                "I reached the maximum number of tool steps for this request. "
                "Please narrow down your request and try again."
            )

        if not final_text:
            final_text = "I completed the lookup but could not generate a summary response."

        warnings = collect_safety_warnings(executed_tools)
        state.add_message("assistant", final_text)

        return AgentResponse(
            conversation_id=state.conversation_id,
            reply=final_text,
            tool_calls=executed_tools,
            warnings=warnings,
            pending_checkout=state.pending_checkout,
            active_cart_id=state.active_cart_id,
        )
