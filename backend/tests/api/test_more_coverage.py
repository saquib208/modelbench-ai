from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from modelbench.providers.schemas import ConnectionResult, ModelResponse, TokenUsage


class FakeProvider:
    provider_type = "openai"
    default_base_url = "https://api.openai.com/v1"

    async def test_connection(self, config: Any) -> ConnectionResult:
        return ConnectionResult(ok=True, status="connected", message="ok", latency_ms=10.0)

    async def generate(self, request: Any, config: Any) -> ModelResponse:
        prompt = request.messages[-1].content.lower() if request.messages else ""
        content = (
            "Tokyo"
            if "japan" in prompt
            else "5"
            if "apples" in prompt
            else "READY"
            if "ready" in prompt
            else "ok"
        )
        return ModelResponse(
            content=content,
            provider="openai",
            model=config.model_name,
            usage=TokenUsage(input_tokens=5, output_tokens=3, total_tokens=8),
            finish_reason="stop",
            latency_ms=12.0,
            metadata={},
        )


@pytest.fixture
def fake_provider(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    provider = FakeProvider()

    def _build(provider_type: str, settings: Any, client: Any = None) -> FakeProvider:
        provider.provider_type = provider_type
        return provider

    monkeypatch.setattr("modelbench.providers.registry.build_provider", _build)
    monkeypatch.setattr("modelbench.registry.service.build_provider", _build)
    monkeypatch.setattr("modelbench.providers.service.build_provider", _build)
    monkeypatch.setattr("modelbench.benchmarks.runner.build_provider", _build)
    return provider


async def test_providers_evaluators_and_prompt_test(
    client: httpx.AsyncClient, fake_provider: FakeProvider
) -> None:
    providers = await client.get("/api/v1/providers")
    assert providers.status_code == 200
    assert isinstance(providers.json(), list)

    evaluators = await client.get("/api/v1/evaluators")
    assert evaluators.status_code == 200
    assert len(evaluators.json()) > 0

    m = (
        await client.post(
            "/api/v1/models",
            json={
                "name": "M1",
                "provider_type": "openai",
                "model_name": "gpt-4o-mini",
                "base_url": "https://api.openai.com/v1",
                "credential_env_var": None,
                "options": {},
                "active": True,
            },
        )
    ).json()
    prompt = await client.post(f"/api/v1/models/{m['id']}/test-prompt", json={"prompt": "Say hi"})
    assert prompt.status_code == 200
    assert prompt.json()["ok"] is True


async def test_dataset_version_cases_and_export(client: httpx.AsyncClient) -> None:
    content = json.dumps(
        [{"test_id": "c1", "input": "hello", "reference_answer": "world", "category": "general"}]
    )
    ds = (
        await client.post(
            "/api/v1/datasets/import",
            json={
                "name": "DS1",
                "format": "json",
                "content": content,
                "category": "General",
                "description": "",
                "owner": "Demo",
                "tags": [],
                "change_summary": "init",
            },
        )
    ).json()
    dsid = ds["id"]
    cases = await client.get(f"/api/v1/datasets/{dsid}/test-cases")
    assert cases.status_code == 200
    versions = await client.get(f"/api/v1/datasets/{dsid}/versions")
    assert versions.status_code == 200
    new_version = await client.post(
        f"/api/v1/datasets/{dsid}/versions", json={"change_summary": "v2"}
    )
    assert new_version.status_code in {200, 201}
    exported = await client.get(f"/api/v1/datasets/{dsid}/export?format=json")
    assert exported.status_code == 200


async def test_reports_list_empty_and_settings(client: httpx.AsyncClient) -> None:
    reports = await client.get("/api/v1/reports")
    assert reports.status_code == 200
    settings = await client.get("/api/v1/settings")
    assert settings.status_code == 200
    keys = await client.get("/api/v1/api-keys")
    assert keys.status_code == 200
    logs = await client.get("/api/v1/audit-logs")
    assert logs.status_code == 200
