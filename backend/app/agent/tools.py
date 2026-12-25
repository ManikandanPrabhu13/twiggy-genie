"""Bridge exposing the existing MCPServer tools to Gemini function calling."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server.mcpserver import MCPServer

logger = logging.getLogger(__name__)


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
    """Dynamically wraps MCPServer tools as Gemini declarations and executes them."""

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
            self._cached_names = {t.name for t in tools}
        return self._cached_names

    async def build_gemini_tools(self) -> list[Any]:
        """Convert registered MCP tools into google.genai types.Tool objects (cached)."""
        if self._cached_gemini_tools is not None:
            return self._cached_gemini_tools

        from google.genai import types

        mcp_tools = await self._server.list_tools()
        self._cached_names = {t.name for t in mcp_tools}
        declarations = [
            types.FunctionDeclaration(
                name=t.name,
                description=t.description or "",
                parameters=_clean_json_schema(getattr(t, "input_schema", None) or getattr(t, "parameters", None)),
            )
            for t in mcp_tools
        ]
        self._cached_gemini_tools = [types.Tool(function_declarations=declarations)]
        return self._cached_gemini_tools

    async def execute_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoke an MCP tool safely and return a normalized JSON dictionary."""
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
