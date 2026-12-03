from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

from google import genai
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from pydantic import PrivateAttr

from .base import Binding, ProviderError
from .service import ProviderService


def _extract_system_instruction(llm_request: LlmRequest, fallback: str) -> str:
    config = getattr(llm_request, "config", None)
    sys_inst = getattr(config, "system_instruction", None) if config is not None else None
    if isinstance(sys_inst, str) and sys_inst.strip():
        return sys_inst
    if sys_inst is not None and hasattr(sys_inst, "parts"):
        joined = "\n".join(p.text for p in (sys_inst.parts or []) if getattr(p, "text", None))
        if joined.strip():
            return joined
    return fallback


def _contents_to_messages(contents: list[Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for content in contents:
        role = getattr(content, "role", None) or "user"
        normalized_role = "assistant" if role in {"model", "assistant"} else "user"
        segments: list[str] = []
        for part in getattr(content, "parts", None) or []:
            if getattr(part, "text", None):
                segments.append(str(part.text))
            elif getattr(part, "function_call", None):
                fc = part.function_call
                segments.append(f"[tool_call:{fc.name}] {json.dumps(fc.args or {}, ensure_ascii=False)}")
            elif getattr(part, "function_response", None):
                fr = part.function_response
                segments.append(
                    f"[tool_result:{fr.name}] {json.dumps(fr.response or {}, ensure_ascii=False)}"
                )
        text = "\n".join(seg for seg in segments if seg).strip()
        if text:
            messages.append({"role": normalized_role, "content": text})
    return messages


class CloudTextLlm(BaseLlm):
    """Text-only ADK adapter; credentials and transport stay private and excluded."""

    _service: ProviderService = PrivateAttr()
    _binding: Binding = PrivateAttr()
    _instruction: str = PrivateAttr()
    _schema: dict | None = PrivateAttr(default=None)
    _allow_tools: bool = PrivateAttr(default=False)
    _allowed_tool_names: frozenset[str] = PrivateAttr(default_factory=frozenset)
    _metadata: dict = PrivateAttr(default_factory=dict)
    _failure: ProviderError | None = PrivateAttr(default=None)

    @property
    def failure(self) -> ProviderError | None:
        return self._failure

    @property
    def metadata(self) -> dict:
        return dict(self._metadata)

    def __init__(
        self,
        service: ProviderService,
        binding: Binding,
        instruction: str,
        schema: dict | None = None,
        *,
        allow_tools: bool = False,
        allowed_tool_names: frozenset[str] | set[str] | None = None,
    ):
        super().__init__(model=binding.model)
        self._service, self._binding = service, binding
        self._instruction, self._schema = instruction, schema
        self._allow_tools = allow_tools
        self._allowed_tool_names = frozenset(allowed_tool_names or ())

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        if llm_request.tools_dict:
            if not self._allow_tools:
                raise ValueError("Interview text tasks do not expose model-selected tools")
            if self._allowed_tool_names and not set(llm_request.tools_dict) <= self._allowed_tool_names:
                raise ValueError("Model requested an unapproved tool")
        instruction = _extract_system_instruction(llm_request, self._instruction)
        messages = _contents_to_messages(llm_request.contents)
        use_messages = messages if (len(messages) > 1 or self._schema is None) else None
        prompt = "\n".join(m["content"] for m in messages) if use_messages is None else ""
        try:
            text, meta = await self._service.generate(
                self._binding, instruction, prompt, self._schema, messages=use_messages
            )
        except ProviderError as exc:
            self._failure = exc
            raise
        self._metadata = dict(meta)
        yield LlmResponse(content=genai.types.Content(role="model", parts=[genai.types.Part(text=text)]))
