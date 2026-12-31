"""Google Gemini provider adapter."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from modelbench.providers.base import BaseProvider, ProviderConfig
from modelbench.providers.schemas import (
    ModelRequest,
    ModelResponse,
    ProviderError,
    TokenUsage,
    ToolCall,
)


class GeminiProvider(BaseProvider):
    """Adapter for the Google Gemini generateContent API."""

    provider_type = "gemini"
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"

    async def _probe(self, config: ProviderConfig) -> None:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        key = self._require_key(self.provider_type, config.api_key)
        await self._request("GET", f"{base_url}/models", headers={"x-goog-api-key": key})

    async def generate(self, request: ModelRequest, config: ProviderConfig) -> ModelResponse:
        base_url = self.validate_base_url(self._base_url(config, self.default_base_url))
        key = self._require_key(self.provider_type, config.api_key)
        system_parts = [message.content for message in request.messages if message.role == "system"]
        contents = [
            {
                "role": "model" if message.role == "assistant" else "user",
                "parts": [{"text": message.content}],
            }
            for message in request.messages
            if message.role != "system"
        ]
        generation_config: dict[str, Any] = {"temperature": request.temperature}
        if request.max_tokens is not None:
            generation_config["maxOutputTokens"] = request.max_tokens
        if request.top_p is not None:
            generation_config["topP"] = request.top_p
        if request.stop:
            generation_config["stopSequences"] = request.stop
        body: dict[str, Any] = {"contents": contents, "generationConfig": generation_config}
        if system_parts:
            body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        payload, latency_ms = await self._request_json(
            "POST",
            f"{base_url}/models/{config.model_name}:generateContent",
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            json_body=body,
        )
        candidates = payload.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ProviderError(
                "Gemini response did not contain any candidates.",
                code="provider_invalid_response",
                provider=self.provider_type,
            )
        first = candidates[0]
        if not isinstance(first, dict):
            raise ProviderError(
                "Gemini response was malformed.",
                code="provider_invalid_response",
                provider=self.provider_type,
            )
        content_payload = first.get("content")
        parts = content_payload.get("parts") if isinstance(content_payload, dict) else None
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        if isinstance(parts, list):
            for part in parts:
                if not isinstance(part, dict):
                    continue
                if isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
                function_call = part.get("functionCall")
                if isinstance(function_call, dict) and isinstance(function_call.get("name"), str):
                    args = function_call.get("args")
                    tool_calls.append(
                        ToolCall(
                            name=function_call["name"],
                            arguments=args if isinstance(args, dict) else {},
                        )
                    )
        usage_payload = payload.get("usageMetadata")
        usage = TokenUsage()
        if isinstance(usage_payload, dict):
            prompt_tokens = usage_payload.get("promptTokenCount")
            candidate_tokens = usage_payload.get("candidatesTokenCount")
            total_tokens = usage_payload.get("totalTokenCount")
            usage = TokenUsage(
                input_tokens=prompt_tokens if isinstance(prompt_tokens, int) else None,
                output_tokens=candidate_tokens if isinstance(candidate_tokens, int) else None,
                total_tokens=total_tokens if isinstance(total_tokens, int) else None,
            )
        finish_reason = first.get("finishReason")
        return ModelResponse(
            content="\n".join(text_parts),
            provider=self.provider_type,
            model=str(payload.get("modelVersion") or config.model_name),
            usage=usage,
            finish_reason=str(finish_reason) if finish_reason is not None else None,
            tool_calls=tool_calls,
            latency_ms=latency_ms,
            metadata={
                "provider_type": self.provider_type,
                "provider_label": "Google Gemini",
                "endpoint": base_url,
            },
        )


class _GeminiPart(BaseModel):
    text: str | None = None
