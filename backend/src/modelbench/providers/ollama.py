"""Ollama local runtime provider adapter."""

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


class OllamaProvider(BaseProvider):
    """Adapter for Ollama's native ``/api/chat`` endpoint."""

    provider_type = "ollama"
    default_base_url = "http://localhost:11434"

    async def _probe(self, config: ProviderConfig) -> None:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        await self._request("GET", f"{base_url}/api/tags")

    async def generate(self, request: ModelRequest, config: ProviderConfig) -> ModelResponse:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        options: dict[str, Any] = {
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            options["num_predict"] = request.max_tokens
        if request.top_p is not None:
            options["top_p"] = request.top_p
        if request.stop:
            options["stop"] = request.stop
        body: dict[str, Any] = {
            "model": config.model_name,
            "messages": self._messages_as_dicts(request.messages),
            "stream": False,
            "options": options,
        }
        if request.tools:
            body["tools"] = request.tools

        payload, latency_ms = await self._request_json(
            "POST",
            f"{base_url}/api/chat",
            headers={"Content-Type": "application/json"},
            json_body=body,
        )
        error = payload.get("error")
        if isinstance(error, str) and error:
            raise ProviderError(
                error[:300],
                code="provider_error",
                provider=self.provider_type,
            )
        message = payload.get("message")
        content = ""
        tool_calls: list[ToolCall] = []
        if isinstance(message, dict):
            raw_content = message.get("content")
            content = raw_content if isinstance(raw_content, str) else ""
            raw_calls = message.get("tool_calls")
            if isinstance(raw_calls, list):
                for raw_call in raw_calls:
                    if not isinstance(raw_call, dict):
                        continue
                    function = raw_call.get("function")
                    if not isinstance(function, dict) or not isinstance(function.get("name"), str):
                        continue
                    arguments = function.get("arguments")
                    tool_calls.append(
                        ToolCall(
                            name=function["name"],
                            arguments=arguments if isinstance(arguments, dict) else {},
                        )
                    )
        prompt_count = payload.get("prompt_eval_count")
        eval_count = payload.get("eval_count")
        input_tokens = prompt_count if isinstance(prompt_count, int) else None
        output_tokens = eval_count if isinstance(eval_count, int) else None
        usage = TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=(
                input_tokens + output_tokens
                if input_tokens is not None and output_tokens is not None
                else None
            ),
        )
        done_reason = payload.get("done_reason")
        return ModelResponse(
            content=content,
            provider=self.provider_type,
            model=str(payload.get("model") or config.model_name),
            usage=usage,
            finish_reason=str(done_reason) if done_reason is not None else None,
            tool_calls=tool_calls,
            latency_ms=latency_ms,
            metadata={
                "provider_type": self.provider_type,
                "provider_label": "Ollama",
                "endpoint": base_url,
            },
        )
