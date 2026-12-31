"""Shared provider adapter contract and HTTP helpers."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx

from modelbench.config import Settings
from modelbench.core.net import EndpointValidationError, validate_endpoint_url
from modelbench.core.types import JsonValue
from modelbench.providers.schemas import (
    ChatMessage,
    ConnectionResult,
    ModelRequest,
    ModelResponse,
    ProviderError,
    TokenUsage,
)

_RETRYABLE_STATUS_CODES = {408, 409, 425, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class ProviderConfig:
    """Resolved connection settings for one provider call."""

    model_name: str
    base_url: str | None = None
    api_key: str | None = None
    options: dict[str, Any] | None = None


def _http_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        text = response.text.strip()
        if not text:
            return f"Provider returned HTTP {response.status_code}."
        return f"Provider returned HTTP {response.status_code}: {text[:240]}"
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str) and message:
                return message[:300]
        if isinstance(error, str) and error:
            return error[:300]
        message = payload.get("message")
        if isinstance(message, str) and message:
            return message[:300]
    return f"Provider returned HTTP {response.status_code}."


def _retry_after_seconds(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


class BaseProvider(ABC):
    """Common interface implemented by every model provider adapter."""

    provider_type: str
    default_base_url: str

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._client = client

    def validate_base_url(self, base_url: str) -> str:
        """Validate a provider endpoint against SSRF policy."""

        allow_private = self.settings.allow_private_endpoints or self.provider_type == "ollama"
        try:
            return validate_endpoint_url(
                base_url,
                allowed_hosts=self.settings.allowed_endpoint_hosts,
                allow_private=allow_private,
            ).rstrip("/")
        except EndpointValidationError as exc:
            raise ProviderError(
                exc.message,
                code=exc.code,
                provider=self.provider_type,
                retryable=False,
            ) from exc

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Perform an HTTP request with normalized failures and bounded retries."""

        attempts = max(1, self.settings.provider_max_retries + 1)
        last_error: ProviderError | None = None
        for attempt in range(attempts):
            started = time.perf_counter()
            error: ProviderError | None = None
            try:
                if self._client is not None:
                    response = await self._client.request(
                        method,
                        url,
                        headers=headers,
                        json=json_body,
                    )
                else:
                    timeout = httpx.Timeout(self.settings.default_timeout_seconds)
                    async with httpx.AsyncClient(timeout=timeout) as client:
                        response = await client.request(
                            method,
                            url,
                            headers=headers,
                            json=json_body,
                        )
            except httpx.TimeoutException:
                error = ProviderError(
                    "Provider request timed out.",
                    code="provider_timeout",
                    provider=self.provider_type,
                    retryable=True,
                    details={"attempt": attempt + 1, "duration_ms": _elapsed_ms(started)},
                )
            except httpx.HTTPError as exc:
                error = ProviderError(
                    f"Provider network error: {type(exc).__name__}.",
                    code="provider_network_error",
                    provider=self.provider_type,
                    retryable=True,
                    details={"attempt": attempt + 1, "duration_ms": _elapsed_ms(started)},
                )
            else:
                if response.status_code < 400:
                    return response
                retryable = response.status_code in _RETRYABLE_STATUS_CODES
                code = (
                    "provider_auth_error"
                    if response.status_code in {401, 403}
                    else "provider_rate_limited"
                    if response.status_code == 429
                    else "provider_http_error"
                )
                error = ProviderError(
                    _http_error_message(response),
                    code=code,
                    provider=self.provider_type,
                    status_code=response.status_code,
                    retryable=retryable,
                    details={
                        "attempt": attempt + 1,
                        "duration_ms": _elapsed_ms(started),
                    },
                )
                if not retryable:
                    raise error
                retry_after = _retry_after_seconds(response)
                if retry_after is not None and attempt + 1 < attempts:
                    await asyncio.sleep(min(retry_after, 2.0))
                    continue
            last_error = error
            if error is None:
                raise ProviderError(
                    "Provider request failed.",
                    code="provider_error",
                    provider=self.provider_type,
                )
            if attempt + 1 < attempts and error.retryable:
                delay = self.settings.provider_retry_delay_seconds * (2**attempt)
                if delay > 0:
                    await asyncio.sleep(min(delay, 2.0))
                continue
            raise error
        raise last_error or ProviderError(
            "Provider request failed.",
            code="provider_error",
            provider=self.provider_type,
        )

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], float]:
        started = time.perf_counter()
        response = await self._request(method, url, headers=headers, json_body=json_body)
        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError(
                "Provider returned a non-JSON response.",
                code="provider_invalid_response",
                provider=self.provider_type,
                status_code=response.status_code,
                retryable=False,
            ) from exc
        if not isinstance(payload, dict):
            raise ProviderError(
                "Provider returned an unexpected response shape.",
                code="provider_invalid_response",
                provider=self.provider_type,
                status_code=response.status_code,
                retryable=False,
            )
        return payload, _elapsed_ms(started)

    async def test_connection(self, config: ProviderConfig) -> ConnectionResult:
        """Verify that the provider endpoint accepts the configured credential."""

        started = time.perf_counter()
        try:
            await self._probe(config)
        except ProviderError as exc:
            return ConnectionResult(
                ok=False,
                status="error",
                message=exc.message,
                latency_ms=_elapsed_ms(started),
                details={"code": exc.code, "status_code": exc.status_code},
            )
        return ConnectionResult(
            ok=True,
            status="connected",
            message="Connection verified.",
            latency_ms=_elapsed_ms(started),
        )

    @abstractmethod
    async def _probe(self, config: ProviderConfig) -> None:
        """Raise ``ProviderError`` when the provider connectivity probe fails."""

    @abstractmethod
    async def generate(self, request: ModelRequest, config: ProviderConfig) -> ModelResponse:
        """Generate a normalized model response."""

    @staticmethod
    def _base_url(config: ProviderConfig, default: str) -> str:
        return (config.base_url or default).rstrip("/")

    @staticmethod
    def _require_key(provider: str, api_key: str | None) -> str:
        if not api_key:
            raise ProviderError(
                "A credential environment variable is required for this provider.",
                code="provider_credential_missing",
                provider=provider,
                retryable=False,
            )
        return api_key

    @staticmethod
    def _messages_as_dicts(messages: list[ChatMessage]) -> list[dict[str, str]]:
        return [{"role": message.role, "content": message.content} for message in messages]

    @staticmethod
    def _openai_content(
        payload: dict[str, Any], provider: str
    ) -> tuple[str, str | None, list[Any]]:
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderError(
                "Provider response did not contain any choices.",
                code="provider_invalid_response",
                provider=provider,
            )
        first = choices[0]
        if not isinstance(first, dict):
            raise ProviderError(
                "Provider response was malformed.",
                code="provider_invalid_response",
                provider=provider,
            )
        message = first.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            content = ""
        tool_calls = message.get("tool_calls") if isinstance(message, dict) else None
        return (
            content,
            first.get("finish_reason"),
            tool_calls if isinstance(tool_calls, list) else [],
        )

    @staticmethod
    def _openai_usage(payload: dict[str, Any]) -> TokenUsage:
        usage = payload.get("usage")
        if not isinstance(usage, dict):
            return TokenUsage()
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        total_tokens = usage.get("total_tokens")
        return TokenUsage(
            input_tokens=input_tokens if isinstance(input_tokens, int) else None,
            output_tokens=output_tokens if isinstance(output_tokens, int) else None,
            total_tokens=total_tokens if isinstance(total_tokens, int) else None,
        )


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


def text_or_empty(value: JsonValue) -> str:
    return value if isinstance(value, str) else ""


def run_with_timeout[T](coro: Awaitable[T], timeout: float) -> Awaitable[T]:
    """Wrap an awaitable with a timeout helper for adapters."""

    async def _runner() -> T:
        try:
            return await asyncio.wait_for(coro, timeout=timeout)
        except TimeoutError as exc:
            raise ProviderError(
                "Provider request timed out.",
                code="provider_timeout",
                retryable=True,
            ) from exc

    return _runner()


RequestHook = Callable[[httpx.Request], Awaitable[None]]
