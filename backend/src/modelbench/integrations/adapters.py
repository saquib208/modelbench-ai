"""HTTP adapters for external application integrations."""

from __future__ import annotations

import json
import os
import time
from typing import Any

import httpx

from modelbench.config import Settings
from modelbench.core.net import EndpointValidationError, validate_endpoint_url
from modelbench.core.types import JsonValue
from modelbench.database.models import ApplicationIntegration
from modelbench.providers.schemas import ConnectionResult

TYPE_LABELS = {
    "rest": "Generic REST",
    "generic_rest": "Generic REST",
    "fastapi": "FastAPI",
    "langserve": "LangServe",
    "langchain": "LangChain",
    "openai_compatible": "OpenAI-Compatible",
}


class IntegrationError(Exception):
    """Normalized application integration failure."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "integration_error",
        status_code: int = 502,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


def validate_application_base_url(
    base_url: str, settings: Settings, *, resolve_dns: bool = True
) -> str:
    """Validate an application base URL against SSRF policy."""

    try:
        return validate_endpoint_url(
            base_url,
            allowed_hosts=settings.allowed_endpoint_hosts,
            allow_private=settings.allow_private_endpoints,
            resolve_dns=resolve_dns,
        ).rstrip("/")
    except EndpointValidationError as exc:
        raise IntegrationError(
            exc.message,
            code=exc.code,
            status_code=422,
            details={"field": "base_url"},
        ) from exc


def validate_path(path: str, *, field: str = "path") -> str:
    """Reject absolute URLs or traversal tricks in path mapping fields."""

    cleaned = path.strip()
    if not cleaned:
        raise IntegrationError(
            f"{field} must not be empty.", code="invalid_mapping", status_code=422
        )
    if "://" in cleaned or cleaned.startswith("//") or "\\" in cleaned:
        raise IntegrationError(
            f"{field} must be a relative path beginning with '/'.",
            code="invalid_mapping",
            status_code=422,
            details={"field": field, "value": path},
        )
    if not cleaned.startswith("/"):
        cleaned = f"/{cleaned}"
    if ".." in cleaned.split("/"):
        raise IntegrationError(
            f"{field} must not contain path traversal segments.",
            code="invalid_mapping",
            status_code=422,
            details={"field": field, "value": path},
        )
    return cleaned


def _auth_headers(application: ApplicationIntegration) -> dict[str, str]:
    if application.auth_type == "none":
        return {}
    env_var = application.credential_env_var
    if not env_var:
        raise IntegrationError(
            "This application requires an auth credential environment variable reference.",
            code="integration_credential_missing",
            status_code=422,
            details={"field": "credential_env_var"},
        )
    secret = os.environ.get(env_var)
    if not secret:
        raise IntegrationError(
            f"Credential environment variable {env_var} is not set.",
            code="integration_credential_missing",
            status_code=422,
            details={"env_var": env_var},
        )
    if application.auth_type == "bearer":
        return {"Authorization": f"Bearer {secret}"}
    header = str((application.options or {}).get("api_key_header") or "x-api-key")
    return {header: secret}


def _dot_path(payload: JsonValue, path: str | None) -> JsonValue:
    if not path:
        return payload
    current = payload
    for part in path.split("."):
        if not part:
            continue
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return None
    return current


def _extract_usage(payload: JsonValue) -> dict[str, int | None]:
    usage = payload.get("usage") if isinstance(payload, dict) else None
    if not isinstance(usage, dict):
        return {"input_tokens": None, "output_tokens": None, "total_tokens": None}
    input_tokens = usage.get("prompt_tokens", usage.get("input_tokens"))
    output_tokens = usage.get("completion_tokens", usage.get("output_tokens"))
    total_tokens = usage.get("total_tokens")
    return {
        "input_tokens": input_tokens if isinstance(input_tokens, int) else None,
        "output_tokens": output_tokens if isinstance(output_tokens, int) else None,
        "total_tokens": total_tokens if isinstance(total_tokens, int) else None,
    }


def _error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        text = response.text.strip()
        return text[:240] or f"Application returned HTTP {response.status_code}."
    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("error") or payload.get("message")
        if isinstance(detail, dict):
            message = detail.get("message")
            if isinstance(message, str) and message:
                return message[:240]
        if isinstance(detail, str) and detail:
            return detail[:240]
    return f"Application returned HTTP {response.status_code}."


class ApplicationAdapter:
    """Shared HTTP behavior for external application calls."""

    def __init__(self, application: ApplicationIntegration, settings: Settings) -> None:
        self.application = application
        self.settings = settings

    def _base_url(self) -> str:
        return validate_application_base_url(self.application.base_url, self.settings)

    async def _request(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        merged_headers = {"Accept": "application/json", **(_auth_headers(self.application))}
        if headers:
            merged_headers.update(headers)
        try:
            response = await client.request(method, url, headers=merged_headers, json=json_body)
        except httpx.TimeoutException as exc:
            raise IntegrationError(
                "Application request timed out.",
                code="integration_timeout",
                status_code=504,
            ) from exc
        except httpx.HTTPError as exc:
            raise IntegrationError(
                f"Application network error: {type(exc).__name__}.",
                code="integration_network_error",
                status_code=502,
            ) from exc
        if response.status_code >= 400:
            code = (
                "integration_auth_error"
                if response.status_code in {401, 403}
                else "integration_http_error"
            )
            raise IntegrationError(
                _error_message(response),
                code=code,
                status_code=502,
                details={"upstream_status": response.status_code},
            )
        return response

    async def test_connection(self, client: httpx.AsyncClient) -> ConnectionResult:
        base_url = self._base_url()
        path = validate_path(
            self.application.health_check_path or "/health", field="health_check_path"
        )
        started = time.perf_counter()
        try:
            response = await self._request(client, "GET", f"{base_url}{path}")
        except IntegrationError as exc:
            return ConnectionResult(
                ok=False,
                status="auth_error" if exc.code == "integration_auth_error" else "error",
                message=exc.message,
                latency_ms=round((time.perf_counter() - started) * 1000, 2),
                details={"code": exc.code, **exc.details},
            )
        return ConnectionResult(
            ok=True,
            status="connected",
            message=f"Health endpoint responded with HTTP {response.status_code}.",
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
            details={"http_status": response.status_code},
        )

    async def invoke(self, client: httpx.AsyncClient, sample_input: JsonValue) -> dict[str, Any]:
        raise NotImplementedError


class RestApplicationAdapter(ApplicationAdapter):
    """Generic REST / FastAPI / LangServe JSON adapter."""

    async def invoke(self, client: httpx.AsyncClient, sample_input: JsonValue) -> dict[str, Any]:
        base_url = self._base_url()
        mapping = self.application.mapping or {}
        request_path = validate_path(
            str(mapping.get("request_path") or "/invoke"),
            field="mapping.request_path",
        )
        input_field = mapping.get("input_field")
        if isinstance(input_field, str) and input_field:
            if mapping.get("wrap_input") is False:
                body = {input_field: sample_input}
            else:
                body = {input_field: sample_input}
        elif isinstance(sample_input, dict):
            body = dict(sample_input)
        else:
            body = {"input": sample_input}
        started = time.perf_counter()
        response = await self._request(
            client,
            "POST",
            f"{base_url}{request_path}",
            json_body=body,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        try:
            payload = response.json()
        except ValueError as exc:
            raise IntegrationError(
                "Application returned a non-JSON response.",
                code="integration_invalid_response",
                status_code=502,
            ) from exc
        output_path = mapping.get("response_path")
        extracted = _dot_path(payload, str(output_path)) if output_path else None
        if extracted is None:
            if isinstance(payload, dict):
                extracted = payload.get("output", payload.get("result", payload))
            else:
                extracted = payload
        if isinstance(extracted, dict) and isinstance(extracted.get("content"), str):
            content = extracted["content"]
        elif isinstance(extracted, (dict, list)):
            content = json.dumps(extracted, ensure_ascii=False)
        else:
            content = str(extracted) if extracted is not None else ""
        tool_calls = []
        if isinstance(payload, dict):
            raw_calls = _dot_path(payload, mapping.get("tool_calls_path"))
            if isinstance(raw_calls, list):
                tool_calls = [call for call in raw_calls if isinstance(call, dict)]
        return {
            "content": content,
            "latency_ms": latency_ms,
            "usage": _extract_usage(payload),
            "model": self.application.name,
            "tool_calls": tool_calls,
            "metadata": {
                "integration_type": self.application.integration_type,
                "endpoint": f"{base_url}{request_path}",
                "http_status": response.status_code,
            },
        }


class OpenAICompatibleApplicationAdapter(ApplicationAdapter):
    """OpenAI-compatible chat completions adapter for external applications."""

    async def invoke(self, client: httpx.AsyncClient, sample_input: JsonValue) -> dict[str, Any]:
        base_url = self._base_url()
        options = self.application.options or {}
        mapping = self.application.mapping or {}
        path = validate_path(
            str(mapping.get("chat_path") or "/chat/completions"),
            field="mapping.chat_path",
        )
        model = str(
            mapping.get("model") or options.get("model") or options.get("model_name") or "default"
        )
        if isinstance(sample_input, list):
            messages = sample_input
        elif isinstance(sample_input, dict) and isinstance(sample_input.get("messages"), list):
            messages = sample_input["messages"]
        elif isinstance(sample_input, dict) and isinstance(sample_input.get("prompt"), str):
            messages = [{"role": "user", "content": sample_input["prompt"]}]
        else:
            messages = [{"role": "user", "content": str(sample_input)}]
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": float(options.get("temperature", 0.0)),
        }
        started = time.perf_counter()
        response = await self._request(
            client,
            "POST",
            f"{base_url}{path}",
            headers={"Content-Type": "application/json"},
            json_body=body,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        try:
            payload = response.json()
        except ValueError as exc:
            raise IntegrationError(
                "Application returned a non-JSON response.",
                code="integration_invalid_response",
                status_code=502,
            ) from exc
        choices = payload.get("choices") if isinstance(payload, dict) else None
        if not isinstance(choices, list) or not choices:
            raise IntegrationError(
                "OpenAI-compatible application response did not contain choices.",
                code="integration_invalid_response",
                status_code=502,
            )
        first = choices[0] if isinstance(choices[0], dict) else {}
        raw_message = first.get("message")
        message = raw_message if isinstance(raw_message, dict) else {}
        raw_content = message.get("content")
        content = raw_content if isinstance(raw_content, str) else ""
        untyped_tool_calls = message.get("tool_calls")
        raw_tool_calls = untyped_tool_calls if isinstance(untyped_tool_calls, list) else []
        tool_calls = []
        for call in raw_tool_calls:
            if not isinstance(call, dict):
                continue
            function = call.get("function")
            if isinstance(function, dict) and isinstance(function.get("name"), str):
                arguments = function.get("arguments", {})
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except ValueError:
                        arguments = {"raw": arguments}
                tool_calls.append(
                    {
                        "id": call.get("id"),
                        "name": function["name"],
                        "arguments": arguments if isinstance(arguments, dict) else {},
                    }
                )
        return {
            "content": content,
            "latency_ms": latency_ms,
            "usage": _extract_usage(payload),
            "model": str(payload.get("model") or model) if isinstance(payload, dict) else model,
            "tool_calls": tool_calls,
            "finish_reason": first.get("finish_reason"),
            "metadata": {
                "integration_type": self.application.integration_type,
                "endpoint": f"{base_url}{path}",
                "http_status": response.status_code,
            },
        }


def build_application_adapter(
    application: ApplicationIntegration,
    settings: Settings,
) -> ApplicationAdapter:
    """Select the adapter matching the application's integration type."""

    if application.integration_type == "openai_compatible":
        return OpenAICompatibleApplicationAdapter(application, settings)
    return RestApplicationAdapter(application, settings)
