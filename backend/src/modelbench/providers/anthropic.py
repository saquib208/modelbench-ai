"""Anthropic Claude provider adapter."""

from __future__ import annotations

from typing import Any

from modelbench.providers.base import BaseProvider, ProviderConfig
from modelbench.providers.schemas import (
    ModelRequest,
    ModelResponse,
    ProviderError,
    TokenUsage,
    ToolCall,
)


class AnthropicProvider(BaseProvider):
    """Adapter for the Anthropic Messages API."""

    provider_type = "anthropic"
    default_base_url = "https://api.anthropic.com/v1"

    def _headers(self, config: ProviderConfig) -> dict[str, str]:
        api_key = self._require_key(self.provider_type, config.api_key)
        return {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }

    async def _probe(self, config: ProviderConfig) -> None:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        await self._request("GET", f"{base_url}/models", headers=self._headers(config))

    async def generate(self, request: ModelRequest, config: ProviderConfig) -> ModelResponse:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        system_parts = [message.content for message in request.messages if message.role == "system"]
        messages = [
            {"role": message.role, "content": message.content}
            for message in request.messages
            if message.role != "system"
        ]
        if not messages:
            raise ProviderError(
                "Anthropic requests require at least one user message.",
                code="invalid_provider_request",
                provider=self.provider_type,
                retryable=False,
            )
        body: dict[str, Any] = {
            "model": config.model_name,
            "max_tokens": request.max_tokens or 1024,
            "messages": messages,
            "temperature": request.temperature,
        }
        if system_parts:
            body["system"] = "\n\n".join(system_parts)
        if request.top_p is not None:
            body["top_p"] = request.top_p
        if request.stop:
            body["stop_sequences"] = request.stop
        if request.tools:
            body["tools"] = request.tools

        payload, latency_ms = await self._request_json(
            "POST",
            f"{base_url}/messages",
            headers=self._headers(config),
            json_body=body,
        )
        content, tool_calls = self._parse_content(payload)
        usage_payload = payload.get("usage")
        usage = TokenUsage()
        if isinstance(usage_payload, dict):
            input_tokens = usage_payload.get("input_tokens")
            output_tokens = usage_payload.get("output_tokens")
            usage = TokenUsage(
                input_tokens=input_tokens if isinstance(input_tokens, int) else None,
                output_tokens=output_tokens if isinstance(output_tokens, int) else None,
                total_tokens=(
                    input_tokens + output_tokens
                    if isinstance(input_tokens, int) and isinstance(output_tokens, int)
                    else None
                ),
            )
        return ModelResponse(
            content=content,
            provider=self.provider_type,
            model=str(payload.get("model") or config.model_name),
            usage=usage,
            finish_reason=(
                str(payload["stop_reason"]) if payload.get("stop_reason") is not None else None
            ),
            tool_calls=tool_calls,
            latency_ms=latency_ms,
            metadata={
                "provider_type": self.provider_type,
                "provider_label": "Anthropic",
                "endpoint": base_url,
            },
        )

    @staticmethod
    def _parse_content(payload: dict[str, Any]) -> tuple[str, list[ToolCall]]:
        blocks = payload.get("content")
        if not isinstance(blocks, list):
            raise ProviderError(
                "Anthropic response did not contain content blocks.",
                code="provider_invalid_response",
                provider="anthropic",
            )
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                text_parts.append(block["text"])
            if block.get("type") == "tool_use":
                name = block.get("name")
                if isinstance(name, str):
                    tool_input = block.get("input")
                    tool_calls.append(
                        ToolCall(
                            id=str(block.get("id")) if block.get("id") else None,
                            name=name,
                            arguments=tool_input if isinstance(tool_input, dict) else {},
                        )
                    )
        return "\n".join(text_parts), tool_calls
