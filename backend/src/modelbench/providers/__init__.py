"""ModelBench provider adapters for hosted and local inference APIs."""

from .anthropic import AnthropicProvider
from .base import BaseProvider, ProviderConfig
from .gemini import GeminiProvider
from .ollama import OllamaProvider
from .openai import OpenAICompatibleProvider
from .registry import PROVIDER_REGISTRY, build_provider, provider_label, supported_provider_types

__all__ = [
    "PROVIDER_REGISTRY",
    "AnthropicProvider",
    "BaseProvider",
    "GeminiProvider",
    "OllamaProvider",
    "OpenAICompatibleProvider",
    "ProviderConfig",
    "build_provider",
    "provider_label",
    "supported_provider_types",
]
