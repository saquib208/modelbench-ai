"""Provider request, response and connection schemas."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

MessageRole = Literal["system", "user", "assistant", "tool"]


class ChatMessage(BaseModel):
    """A single chat message sent to a provider."""

    role: MessageRole
    content: str
    name: str | None = None


class ModelRequest(BaseModel):
    """Normalized generation request shared by every provider adapter."""

    messages: list[ChatMessage]
    temperature: float = 0.0
    max_tokens: int | None = None
    top_p: float | None = None
    stop: list[str] | None = None
    tools: list[dict[str, Any]] | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class TokenUsage(BaseModel):
    """Token counts reported by a provider. Missing values stay ``None``."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class ToolCall(BaseModel):
    """A tool invocation requested by a model response."""

    id: str | None = None
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ModelResponse(BaseModel):
    """Normalized model response preserving provider metadata."""

    content: str
    provider: str
    model: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    finish_reason: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    latency_ms: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConnectionResult(BaseModel):
    """Outcome of a provider or application connectivity test."""

    ok: bool
    status: str
    message: str
    latency_ms: float | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ProviderError(Exception):
    """Normalized provider failure with retryability metadata."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "provider_error",
        provider: str | None = None,
        status_code: int | None = None,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe normalized error payload."""

        return {
            "code": self.code,
            "message": self.message,
            "provider": self.provider,
            "status_code": self.status_code,
            "retryable": self.retryable,
            "details": self.details,
        }
