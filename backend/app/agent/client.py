"""Centralized async Gemini client using the official google-genai SDK."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = frozenset({"", "your_gemini_api_key_here", "change-me"})


class GeminiUnavailableError(Exception):
    """Raised when Gemini cannot be invoked (missing key, timeout, or API error)."""

    def __init__(self, message: str, *, code: str = "gemini_unavailable", status_code: int = 503):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


@dataclass
class ToolCallRequest:
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    call_id: str | None = None


@dataclass
class GeminiResult:
    text: str = ""
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    model_content: Any | None = None


class GeminiClient:
    """Thin async wrapper around google.genai.Client with timeout & secret safety."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float = 30.0,
        client: Any | None = None,
    ):
        self._api_key = (settings.gemini_api_key if api_key is None else api_key).strip()
        self.model = (settings.gemini_model if model is None else model).strip() or "gemini-3.5-flash-lite"
        self.timeout_seconds = timeout_seconds
        self._client = client

    @property
    def is_configured(self) -> bool:
        if self._client is not None:
            return True
        return self._api_key not in _PLACEHOLDER_KEYS

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self.is_configured:
            raise GeminiUnavailableError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in your environment.",
                code="gemini_not_configured",
                status_code=503,
            )
        from google import genai

        self._client = genai.Client(api_key=self._api_key)
        return self._client

    async def generate(
        self,
        contents: list[Any],
        *,
        system_instruction: str,
        tools: list[Any] | None = None,
        temperature: float = 0.2,
    ) -> GeminiResult:
        """Send an async generation request to Gemini and normalize the response."""
        client = self._get_client()
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            tools=tools or None,
        )
        logger.info("Sending Gemini request model=%s tool_count=%d", self.model, len(tools or []))
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                ),
                timeout=self.timeout_seconds,
            )
        except TimeoutError as exc:
            logger.warning("Gemini request timed out model=%s timeout=%ss", self.model, self.timeout_seconds)
            raise GeminiUnavailableError(
                "Gemini request timed out.",
                code="gemini_timeout",
                status_code=504,
            ) from exc
        except GeminiUnavailableError:
            raise
        except Exception as exc:
            logger.warning("Gemini request failed model=%s error_type=%s", self.model, type(exc).__name__)
            raise GeminiUnavailableError(
                "Gemini service is temporarily unavailable.",
                code="gemini_error",
                status_code=502,
            ) from exc

        text_parts: list[str] = []
        calls: list[ToolCallRequest] = []

        function_calls = getattr(response, "function_calls", None) or []
        for fc in function_calls:
            name = getattr(fc, "name", "")
            raw_args = getattr(fc, "args", None)
            args = dict(raw_args) if isinstance(raw_args, dict) else {}
            call_id = getattr(fc, "id", None)
            if name:
                calls.append(ToolCallRequest(name=name, args=args, call_id=call_id))

        candidates = getattr(response, "candidates", None) or []
        model_content = getattr(candidates[0], "content", None) if candidates else None

        # Extract text parts directly from model_content to avoid the google-genai
        # warning emitted by response.text when function_call parts are present.
        if model_content is not None:
            for part in getattr(model_content, "parts", None) or []:
                if getattr(part, "function_call", None) is not None:
                    continue
                part_text = getattr(part, "text", None)
                if isinstance(part_text, str) and part_text.strip():
                    text_parts.append(part_text.strip())
        elif not calls:
            text = getattr(response, "text", None)
            if isinstance(text, str) and text.strip():
                text_parts.append(text.strip())

        return GeminiResult(
            text="\n".join(text_parts),
            tool_calls=calls,
            model_content=model_content,
        )
