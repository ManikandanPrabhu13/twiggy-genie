"""Bridge exposing the exact 8 competition MCP tools to Gemini function calling."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.mcp.auth import authenticated_user_context

logger = logging.getLogger(__name__)

# Strict allowlist: Gemini may see and invoke ONLY these 8 competition tools.
COMPETITION_TOOLS: frozenset[str] = frozenset({
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
})


def _clean_json_schema(schema: dict[str, Any] | None) -> dict[str, Any]:
    """Strip JSON Schema keys not accepted by Gemini FunctionDeclaration."""
    if not isinstance(schema, dict):
        return {"type": "OBJECT", "properties": {}}
    allowed = {"type", "description", "properties", "required", "items", "enum"}
    cleaned: dict[str, Any] = {}
    for key, value in schema.items():
        if key not in allowed:
            continue
        if key == "type" and isinstance(value, str):
            cleaned[key] = value.upper()
        elif key == "properties" and isinstance(value, dict):
            cleaned[key] = {k: _clean_json_schema(v) for k, v in value.items()}
        elif key == "items" and isinstance(value, dict):
            cleaned[key] = _clean_json_schema(value)
        else:
            cleaned[key] = value
    if "anyOf" in schema and "type" not in cleaned:
        non_null = [
            opt for opt in schema["anyOf"]
            if isinstance(opt, dict) and opt.get("type") != "null"
        ]
        if non_null:
            cleaned.update(_clean_json_schema(non_null[0]))
    if "type" not in cleaned:
        cleaned["type"] = "OBJECT" if "properties" in cleaned else "STRING"
    return cleaned


class MCPToolBridge:
    """Wraps strictly the 8 competition MCP tools and executes them with verified auth."""

    def __init__(self, mcp_server: MCPServer):
        self._server = mcp_server
        self._cached_names: set[str] | None = None
        self._cached_gemini_tools: list[Any] | None = None

    def invalidate_cache(self) -> None:
        """Clear cached tool declarations if tools are dynamically added/removed."""
        self._cached_names = None
        self._cached_gemini_tools = None

    async def list_tool_names(self) -> set[str]:
        if self._cached_names is None:
            tools = await self._server.list_tools()
            self._cached_names = {t.name for t in tools if t.name in COMPETITION_TOOLS}
        return self._cached_names

    async def build_gemini_tools(self) -> list[Any]:
        """Convert ONLY the 8 competition MCP tools into Gemini FunctionDeclarations."""
        if self._cached_gemini_tools is not None:
            return self._cached_gemini_tools

        from google.genai import types

        mcp_tools = await self._server.list_tools()
        allowed_tools = [t for t in mcp_tools if t.name in COMPETITION_TOOLS]
        self._cached_names = {t.name for t in allowed_tools}
        declarations = [
            types.FunctionDeclaration(
                name=t.name,
                description=t.description or "",
                parameters=_clean_json_schema(
                    getattr(t, "input_schema", None) or getattr(t, "parameters", None)
                ),
            )
            for t in allowed_tools
        ]
        self._cached_gemini_tools = [types.Tool(function_declarations=declarations)]
        return self._cached_gemini_tools

    async def execute_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        user_id: int,
    ) -> dict[str, Any]:
        """Invoke an allowlisted MCP tool inside authenticated_user_context(user_id)."""
        if name not in COMPETITION_TOOLS:
            return {
                "ok": False,
                "error": {
                    "code": "tool_not_allowed",
                    "status_code": 403,
                    "message": f"Tool '{name}' is not allowed for the Gemini agent.",
                },
            }
        names = await self.list_tool_names()
        if name not in names:
            return {
                "ok": False,
                "error": {
                    "code": "unknown_tool",
                    "status_code": 400,
                    "message": f"Tool '{name}' is not registered.",
                },
            }
        try:
            with authenticated_user_context(user_id):
                result = await self._server.call_tool(name, arguments)
            structured = getattr(result, "structured_content", None)
            if isinstance(structured, dict):
                return structured
            content = getattr(result, "content", None)
            if content:
                text = getattr(content[0], "text", None)
                if text:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        return parsed
            return {"ok": True, "result": str(result)}
        except Exception as exc:
            logger.warning("MCP tool execution failed tool=%s error_type=%s", name, type(exc).__name__)
            return {
                "ok": False,
                "error": {
                    "code": "tool_execution_error",
                    "status_code": 500,
                    "message": "Tool execution failed.",
                },
            }
