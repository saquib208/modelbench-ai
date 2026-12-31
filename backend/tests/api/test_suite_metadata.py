from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from modelbench.providers.schemas import ConnectionResult, ModelResponse, TokenUsage


class SuiteFakeProvider:
    provider_type = "openai"
    default_base_url = "https://api.openai.com/v1"

    async def test_connection(self, config: Any) -> ConnectionResult:
        return ConnectionResult(
            ok=True,
            status="connected",
            message="ok",
            latency_ms=10.0,
            checked_at="2026-12-27T00:00:00Z",
        )

    async def generate(self, request: Any, config: Any) -> ModelResponse:
        prompt = request.messages[-1].content.lower() if request.messages else ""
        if "japan" in prompt:
            content = "Tokyo"
        elif "apples" in prompt:
            content = "5"
        elif "ready" in prompt:
            content = "READY"
        else:
            content = "ok"
        return ModelResponse(
            content=content,
            provider="openai",
            model=config.model_name,
            usage=TokenUsage(
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                cost_estimate_usd=0.001,
            ),
            finish_reason="stop",
            latency_ms=12.0,
            metadata={},
        )


@pytest.fixture
def suite_provider(monkeypatch: pytest.MonkeyPatch) -> SuiteFakeProvider:
    provider = SuiteFakeProvider()

    def _build(provider_type: str, settings: Any = None, client: Any = None) -> SuiteFakeProvider:
        provider.provider_type = provider_type
        return provider

    monkeypatch.setattr("modelbench.providers.registry.build_provider", _build)
    monkeypatch.setattr("modelbench.registry.service.build_provider", _build)
    monkeypatch.setattr("modelbench.providers.service.build_provider", _build)
    monkeypatch.setattr("modelbench.benchmarks.runner.build_provider", _build)
    return provider


async def _import_dataset(
    client: httpx.AsyncClient,
    *,
    name: str = "Suite Smoke Set",
    with_context: bool = False,
) -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "test_id": "c1",
            "category": "factuality",
            "input": "What is the capital of Japan? Answer in one word.",
            "reference_answer": "Tokyo",
            "expected_output": "Tokyo",
            "severity": "medium",
        },
        {
            "test_id": "c2",
            "category": "reasoning",
            "input": "If you have 3 apples and buy 2 more, how many apples do you have? Answer with the number only.",
            "reference_answer": "5",
            "expected_output": "5",
            "severity": "medium",
        },
        {
            "test_id": "c3",
            "category": "instruction",
            "input": "Reply with only the word: READY",
            "reference_answer": "READY",
            "expected_output": "READY",
            "severity": "low",
        },
    ]
    if with_context:
        for case in cases:
            case["context"] = ["Tokyo is the capital of Japan.", "3 + 2 = 5"]
    response = await client.post(
        "/api/v1/datasets/import",
        json={
            "name": name,
            "description": "suite metadata test dataset",
            "category": "Smoke",
            "format": "json",
            "content": json.dumps(cases),
            "change_summary": "init",
        },
    )
    assert response.status_code == 201
    return response.json()


async def _create_model(client: httpx.AsyncClient) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/models",
        json={
            "name": "Suite Model",
            "provider_type": "openai",
            "model_name": "gpt-4o-mini",
            "base_url": "https://api.openai.com/v1",
            "credential_env_var": None,
            "options": {},
            "active": True,
        },
    )
    assert response.status_code == 201
    return response.json()


async def test_template_metadata_and_immutable_versions(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/test-suites")
    assert response.status_code == 200
    suites = response.json()
    rag = next(item for item in suites if item["id"] == "builtin-q4-enterprise-rag-gate")
    assert rag["built_in"] is True
    assert rag["locked"] is True
    assert rag["dataset_name"] is None
    assert rag["dataset_hint"] == "finqa-compliance"
    assert rag["run_status"] == "not_run"
    assert rag["usage_count"] == 0
    assert rag["versions_count"] == 1
    assert rag["version_id"] == "builtin-q4-enterprise-rag-gate@v3.4"
    requirement_keys = {item["key"] for item in rag["data_requirements"]}
    assert {"context", "grounding"} <= requirement_keys
    schema_template = next(
        item for item in suites if item["id"] == "builtin-json-schema-strictness"
    )
    assert {"schema", "expected_output"} <= {
        item["key"] for item in schema_template["data_requirements"]
    }

    versions = await client.get("/api/v1/test-suites/builtin-q4-enterprise-rag-gate/versions")
    assert versions.status_code == 200
    version_body = versions.json()
    assert version_body["immutable"] is True
    assert len(version_body["versions"]) == 1
    assert version_body["versions"][0]["immutable"] is True
    assert version_body["versions"][0]["current"] is True

    blocked = await client.patch(
        "/api/v1/test-suites/builtin-q4-enterprise-rag-gate",
        json={"description": "should not work"},
    )
    assert blocked.status_code == 409


async def test_dataset_profile_and_suite_recommendations(client: httpx.AsyncClient) -> None:
    dataset = await _import_dataset(client, with_context=True)
    version_id = dataset["latest_version"]["id"]

    response = await client.get(
        "/api/v1/test-suites/recommendations",
        params={"dataset_version_id": version_id},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["dataset"]["name"] == "Suite Smoke Set"
    profile = body["profile"]
    assert profile["met"]["reference_answer"] is True
    assert profile["met"]["context"] is True
    assert profile["met"]["expected_behavior"] is False
    assert profile["met"]["expected_tool_calls"] is False

    recommendations = body["recommendations"]
    factual = next(
        item for item in recommendations if item["id"] == "builtin-factual-accuracy-core"
    )
    rag = next(item for item in recommendations if item["id"] == "builtin-q4-enterprise-rag-gate")
    schema = next(
        item for item in recommendations if item["id"] == "builtin-json-schema-strictness"
    )
    assert factual["recommendation"]["compatible"] is True
    assert schema["recommendation"]["compatible"] is False
    assert "JSON schema" in schema["recommendation"]["missing_fields"]
    assert rag["recommendation"]["compatible"] is True

    compatible = [item for item in recommendations if item["recommendation"]["compatible"]]
    incompatible = [item for item in recommendations if not item["recommendation"]["compatible"]]
    if compatible and incompatible:
        assert recommendations.index(compatible[0]) < recommendations.index(incompatible[0])

    missing = await client.get(
        "/api/v1/test-suites/recommendations",
        params={"dataset_version_id": "missing-version"},
    )
    assert missing.status_code == 404


async def test_custom_suite_version_history_and_legacy_snapshot(client: httpx.AsyncClient) -> None:
    dataset = await _import_dataset(client, name="Suite Version Set")
    version_id = dataset["latest_version"]["id"]
    created = await client.post(
        "/api/v1/test-suites",
        json={
            "name": "Versioned Suite",
            "description": "initial",
            "category": "Smoke",
            "version_label": "v1.0",
            "dataset_version_id": version_id,
            "evaluators": [{"key": "exact_match", "weight": 1.0, "threshold": 0.5}],
            "hard_gates": [],
            "pass_threshold": 0.7,
        },
    )
    assert created.status_code == 201
    suite_id = created.json()["id"]
    assert created.json()["version_id"] == created.json()["versions"][0]["id"]

    updated = await client.patch(
        f"/api/v1/test-suites/{suite_id}",
        json={"pass_threshold": 0.8},
    )
    assert updated.status_code == 200
    assert updated.json()["version_label"] == "v1.1"
    assert updated.json()["versions_count"] == 2

    status_only = await client.patch(
        f"/api/v1/test-suites/{suite_id}",
        json={"status": "needs_review"},
    )
    assert status_only.status_code == 200
    assert status_only.json()["versions_count"] == 2

    history = await client.get(f"/api/v1/test-suites/{suite_id}/versions")
    assert history.status_code == 200
    versions = history.json()["versions"]
    assert [item["version_label"] for item in versions] == ["v1.1", "v1.0"]
    assert versions[0]["current"] is True
    assert versions[1]["current"] is False
    assert versions[0]["pass_threshold"] == 0.8
    assert versions[1]["pass_threshold"] == 0.7
    assert all(item["immutable"] is True for item in versions)

    cloned = await client.post(
        f"/api/v1/test-suites/{suite_id}/duplicate",
        json={"name": "Versioned Suite Copy"},
    )
    assert cloned.status_code == 201
    assert cloned.json()["versions_count"] == 1
    assert cloned.json()["version_label"] == "v1.1"

    deleted = await client.delete(f"/api/v1/test-suites/{suite_id}")
    assert deleted.status_code == 200


async def test_suite_usage_last_run_and_report_link(
    client: httpx.AsyncClient,
    suite_provider: SuiteFakeProvider,
) -> None:
    model = await _create_model(client)
    dataset = await _import_dataset(client, name="Suite Usage Set")
    version_id = dataset["latest_version"]["id"]
    suite_response = await client.post(
        "/api/v1/test-suites",
        json={
            "name": "Usage Suite",
            "description": "usage tracking",
            "category": "Smoke",
            "version_label": "v1.0",
            "dataset_version_id": version_id,
            "evaluators": [{"key": "exact_match", "weight": 1.0, "threshold": 0.5}],
            "hard_gates": [],
            "pass_threshold": 0.7,
        },
    )
    assert suite_response.status_code == 201
    suite_id = suite_response.json()["id"]
    created_only = await client.post(
        "/api/v1/experiments",
        json={
            "name": "Unrun Usage Experiment",
            "description": "",
            "experiment_type": "benchmark",
            "dataset_version_id": version_id,
            "target_ids": [model["id"]],
            "suite_ids": [suite_id],
            "config": {"repetitions": 1, "concurrency": 1},
        },
    )
    assert created_only.status_code == 201
    before_run = await client.get(f"/api/v1/test-suites/{suite_id}")
    assert before_run.json()["usage_count"] == 0
    assert before_run.json()["run_status"] == "not_run"

    experiment = await client.post(
        "/api/v1/experiments",
        json={
            "name": "Usage Experiment",
            "description": "",
            "experiment_type": "benchmark",
            "dataset_version_id": version_id,
            "target_ids": [model["id"]],
            "suite_ids": [suite_id],
            "config": {"repetitions": 1, "concurrency": 1},
        },
    )
    assert experiment.status_code == 201
    experiment_id = experiment.json()["id"]
    run = await client.post(
        f"/api/v1/experiments/{experiment_id}/run",
        json={"generate_report": True},
    )
    assert run.status_code == 200

    detail = await client.get(f"/api/v1/test-suites/{suite_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["usage_count"] == 1
    assert body["run_status"] == "passing"
    assert body["last_run"]["experiment_id"] == experiment_id
    assert body["last_run"]["run_status"] == "passing"
    assert body["last_run"]["report_id"]
    assert body["last_run"]["quality_score"] is not None
