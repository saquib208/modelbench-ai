"""OpenAI and OpenAI-compatible provider adapters."""

from __future__ import annotations

import json
from typing import Any

import httpx

from modelbench.config import Settings
from modelbench.providers.base import BaseProvider, ProviderConfig, text_or_empty
from modelbench.providers.schemas import (
    ModelRequest,
    ModelResponse,
    ToolCall,
)


class OpenAICompatibleProvider(BaseProvider):
    """Adapter for OpenAI Chat Completions compatible endpoints.

    The same adapter serves OpenAI, NVIDIA NIM, OpenRouter and custom
    OpenAI-compatible runtimes with provider-specific defaults.
    """

    provider_type = "openai"
    default_base_url = "https://api.openai.com/v1"

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
        provider_type: str | None = None,
        default_base_url: str | None = None,
        requires_key: bool = True,
    ) -> None:
        super().__init__(settings, client=client)
        if provider_type is not None:
            self.provider_type = provider_type
        if default_base_url is not None:
            self.default_base_url = default_base_url
        self.requires_key = requires_key

    def _api_key(self, config: ProviderConfig) -> str | None:
        if not self.requires_key:
            return config.api_key
        return self._require_key(self.provider_type, config.api_key)

    def _headers(self, config: ProviderConfig) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = self._api_key(config)
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        if self.provider_type == "openrouter":
            headers["HTTP-Referer"] = "https://modelbench.ai"
            headers["X-Title"] = "ModelBench AI"
        return headers

    async def _probe(self, config: ProviderConfig) -> None:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        await self._request("GET", f"{base_url}/models", headers=self._headers(config))

    async def generate(self, request: ModelRequest, config: ProviderConfig) -> ModelResponse:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        body: dict[str, Any] = {
            "model": config.model_name,
            "messages": self._messages_as_dicts(request.messages),
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        if request.top_p is not None:
            body["top_p"] = request.top_p
        if request.stop:
            body["stop"] = request.stop
        if request.tools:
            body["tools"] = request.tools

        payload, latency_ms = await self._request_json(
            "POST",
            f"{base_url}/chat/completions",
            headers=self._headers(config),
            json_body=body,
        )
        content, finish_reason, raw_tool_calls = self._openai_content(payload, self.provider_type)
        tool_calls: list[ToolCall] = []
        for raw_call in raw_tool_calls:
            if not isinstance(raw_call, dict):
                continue
            function = raw_call.get("function")
            if not isinstance(function, dict):
                continue
            name = function.get("name")
            if not isinstance(name, str) or not name:
                continue
            arguments: Any = function.get("arguments", {})
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    arguments = {"raw": arguments}
            if not isinstance(arguments, dict):
                arguments = {"value": arguments}
            tool_calls.append(
                ToolCall(
                    id=text_or_empty(raw_call.get("id")) or None,
                    name=name,
                    arguments=arguments,
                )
            )
        return ModelResponse(
            content=content,
            provider=self.provider_type,
            model=text_or_empty(payload.get("model")) or config.model_name,
            usage=self._openai_usage(payload),
            finish_reason=finish_reason if isinstance(finish_reason, str) else None,
            tool_calls=tool_calls,
            latency_ms=latency_ms,
            metadata={
                "provider_type": self.provider_type,
                "provider_label": provider_label(self.provider_type),
                "endpoint": base_url,
            },
        )


class OpenAIProvider(OpenAICompatibleProvider):
    """Official OpenAI Chat Completions adapter."""

    provider_type = "openai"
    default_base_url = "https://api.openai.com/v1"


class NVIDIAProvider(OpenAICompatibleProvider):
    """NVIDIA NIM OpenAI-compatible adapter."""

    provider_type = "nvidia"
    default_base_url = "https://integrate.api.nvidia.com/v1"


class OpenRouterProvider(OpenAICompatibleProvider):
    """OpenRouter OpenAI-compatible adapter."""

    provider_type = "openrouter"
    default_base_url = "https://openrouter.ai/api/v1"


class CustomOpenAIProvider(OpenAICompatibleProvider):
    """Custom OpenAI-compatible endpoint adapter."""

    provider_type = "custom_openai"
    default_base_url = "http://localhost:8000/v1"
    requires_key = False

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            settings,
            client=client,
            provider_type=self.provider_type,
            default_base_url=self.default_base_url,
            requires_key=False,
        )


def provider_label(provider_type: str) -> str:
    """Return the human-readable provider label used in API responses."""

    labels = {
        "openai": "OpenAI",
        "anthropic": "Anthropic",
        "gemini": "Google Gemini",
        "nvidia": "NVIDIA",
        "ollama": "Ollama",
        "openrouter": "OpenRouter",
        "custom_openai": "Custom OpenAI-Compatible",
    }
    return labels.get(provider_type, provider_type.replace("_", " ").title())
