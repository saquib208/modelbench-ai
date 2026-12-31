"""Provider registry and factory."""

from __future__ import annotations

from collections.abc import Callable

import httpx

from modelbench.config import Settings
from modelbench.providers.anthropic import AnthropicProvider
from modelbench.providers.base import BaseProvider
from modelbench.providers.gemini import GeminiProvider
from modelbench.providers.ollama import OllamaProvider
from modelbench.providers.openai import (
    CustomOpenAIProvider,
    NVIDIAProvider,
    OpenAICompatibleProvider,
    OpenRouterProvider,
    provider_label,
)

ProviderFactory = Callable[[Settings, httpx.AsyncClient | None], BaseProvider]


def _openai_like(
    provider_type: str,
    default_base_url: str,
    *,
    requires_key: bool = True,
) -> Callable[..., BaseProvider]:
    def _factory(
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> BaseProvider:
        return OpenAICompatibleProvider(
            settings,
            client=client,
            provider_type=provider_type,
            default_base_url=default_base_url,
            requires_key=requires_key,
        )

    return _factory


def _anthropic_factory(settings: Settings, client: httpx.AsyncClient | None) -> BaseProvider:
    return AnthropicProvider(settings, client=client)


def _gemini_factory(settings: Settings, client: httpx.AsyncClient | None) -> BaseProvider:
    return GeminiProvider(settings, client=client)


def _ollama_factory(settings: Settings, client: httpx.AsyncClient | None) -> BaseProvider:
    return OllamaProvider(settings, client=client)


def _custom_openai_factory(settings: Settings, client: httpx.AsyncClient | None) -> BaseProvider:
    return CustomOpenAIProvider(settings, client=client)


PROVIDER_REGISTRY: dict[str, ProviderFactory] = {
    "openai": _openai_like("openai", "https://api.openai.com/v1"),
    "anthropic": _anthropic_factory,
    "gemini": _gemini_factory,
    "nvidia": _openai_like("nvidia", "https://integrate.api.nvidia.com/v1"),
    "openrouter": _openai_like("openrouter", "https://openrouter.ai/api/v1"),
    "ollama": _ollama_factory,
    "custom_openai": _custom_openai_factory,
}


def supported_provider_types() -> list[str]:
    """Return the registered provider types in stable display order."""

    return [
        "openai",
        "anthropic",
        "gemini",
        "nvidia",
        "ollama",
        "openrouter",
        "custom_openai",
    ]


def build_provider(
    provider_type: str,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> BaseProvider:
    """Instantiate a provider adapter from the registry."""

    normalized = provider_type.strip().lower()
    aliases = {
        "google": "gemini",
        "google_gemini": "gemini",
        "custom": "custom_openai",
        "openai_compatible": "custom_openai",
        "claude": "anthropic",
    }
    normalized = aliases.get(normalized, normalized)
    factory = PROVIDER_REGISTRY.get(normalized)
    if factory is None:
        available = ", ".join(supported_provider_types())
        from modelbench.providers.schemas import ProviderError

        raise ProviderError(
            f"Unsupported provider type {provider_type!r}. Available providers: {available}.",
            code="unsupported_provider",
            provider=provider_type,
            retryable=False,
        )
    return factory(settings, client)


__all__ = [
    "PROVIDER_REGISTRY",
    "NVIDIAProvider",
    "OpenAICompatibleProvider",
    "OpenRouterProvider",
    "build_provider",
    "provider_label",
    "supported_provider_types",
]
