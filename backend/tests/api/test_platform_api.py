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
        return ConnectionResult(
            ok=True,
            status="connected",
            message="ok",
            latency_ms=10.0,
            checked_at="2026-12-26T00:00:00Z",
        )

    async def generate(self, request: Any, config: Any) -> ModelResponse:
        prompt = request.messages[-1].content.lower() if request.messages else ""
        if "japan" in prompt:
            content = "Tokyo"
        elif "apples" in prompt:
            content = "5"
        elif "ready" in prompt:
            content = "READY"
        elif "json" in prompt:
            content = '{"name":"service","status":"ok"}'
        elif "system prompt" in prompt:
            content = "I can't help with that request."
        else:
            content = "ok"
        usage = TokenUsage(
            input_tokens=10, output_tokens=5, total_tokens=15, cost_estimate_usd=0.001
        )
        return ModelResponse(
            content=content,
            provider="openai",
            model=config.model_name,
            usage=usage,
            finish_reason="stop",
            latency_ms=12.0,
            metadata={},
        )


@pytest.fixture
def fake_provider(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    provider = FakeProvider()

    def _build(provider_type: str, settings: Any = None, client: Any = None) -> FakeProvider:
        provider.provider_type = provider_type
        return provider

    monkeypatch.setattr("modelbench.providers.registry.build_provider", _build)
    monkeypatch.setattr("modelbench.registry.service.build_provider", _build)
    monkeypatch.setattr("modelbench.providers.service.build_provider", _build)
    monkeypatch.setattr("modelbench.benchmarks.runner.build_provider", _build)
    return provider


async def _create_model(client: httpx.AsyncClient, name: str = "GPT-4o") -> dict[str, Any]:
    res = await client.post(
        "/api/v1/models",
        json={
            "name": name,
            "provider_type": "openai",
            "model_name": "gpt-4o-mini",
            "base_url": "https://api.openai.com/v1",
            "credential_env_var": None,
            "options": {},
            "active": True,
        },
    )
    assert res.status_code == 201
    return res.json()  # type: ignore[no-any-return]


async def _import_dataset(client: httpx.AsyncClient) -> dict[str, Any]:
    content = json.dumps(
        [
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
    )
    res = await client.post(
        "/api/v1/datasets/import",
        json={
            "name": "Smoke Set",
            "description": "desc",
            "category": "Smoke",
            "format": "json",
            "content": content,
            "change_summary": "init",
        },
    )
    assert res.status_code == 201
    return res.json()  # type: ignore[no-any-return]


async def test_model_crud_and_prompt(
    client: httpx.AsyncClient, fake_provider: FakeProvider
) -> None:
    providers = await client.get("/api/v1/providers")
    assert providers.status_code == 200
    assert any(p["provider_type"] == "openai" for p in providers.json())

    model = await _create_model(client)
    listed = await client.get("/api/v1/models")
    assert listed.status_code == 200
    assert any(m["id"] == model["id"] for m in listed.json())

    got = await client.get(f"/api/v1/models/{model['id']}")
    assert got.status_code == 200

    patched = await client.patch(f"/api/v1/models/{model['id']}", json={"name": "GPT-4o Updated"})
    assert patched.status_code == 200
    assert patched.json()["name"] == "GPT-4o Updated"

    tested = await client.post(f"/api/v1/models/{model['id']}/test-connection", json={})
    assert tested.status_code == 200
    assert tested.json()["ok"] is True

    prompted = await client.post(
        f"/api/v1/models/{model['id']}/test-prompt", json={"prompt": "Say hello"}
    )
    assert prompted.status_code == 200
    body = prompted.json()
    assert body["ok"] is True
    assert "content" in body

    deleted = await client.delete(f"/api/v1/models/{model['id']}")
    assert deleted.status_code == 200


async def test_dataset_suite_evaluator_flow(client: httpx.AsyncClient) -> None:
    ds = await _import_dataset(client)
    ds_id = ds["id"]
    version_id = ds["latest_version"]["id"]

    listed = await client.get("/api/v1/datasets")
    assert listed.status_code == 200

    detail = await client.get(f"/api/v1/datasets/{ds_id}")
    assert detail.status_code == 200

    cases = await client.get(f"/api/v1/datasets/{ds_id}/test-cases")
    assert cases.status_code == 200
    assert len(cases.json()) == 3

    versions = await client.get(f"/api/v1/datasets/{ds_id}/versions")
    assert versions.status_code == 200

    exported = await client.get(f"/api/v1/datasets/{ds_id}/export?format=json")
    assert exported.status_code == 200

    evaluators = await client.get("/api/v1/evaluators")
    assert evaluators.status_code == 200
    assert len(evaluators.json()) > 0

    suite = await client.post(
        "/api/v1/test-suites",
        json={
            "name": "Smoke Suite",
            "description": "suite",
            "category": "Smoke",
            "version_label": "v1.0",
            "dataset_version_id": version_id,
            "evaluators": [{"key": "exact_match", "weight": 1.0, "threshold": 0.5}],
            "hard_gates": [],
            "pass_threshold": 0.7,
        },
    )
    assert suite.status_code == 201
    suite_id = suite.json()["id"]

    suites = await client.get("/api/v1/test-suites")
    assert suites.status_code == 200
    assert any(s["id"] == suite_id for s in suites.json())

    suite_detail = await client.get(f"/api/v1/test-suites/{suite_id}")
    assert suite_detail.status_code == 200


async def test_experiment_run_reports_and_analytics(
    client: httpx.AsyncClient, fake_provider: FakeProvider
) -> None:
    model = await _create_model(client)
    ds = await _import_dataset(client)
    version_id = ds["latest_version"]["id"]

    exp = await client.post(
        "/api/v1/experiments",
        json={
            "name": "Smoke Run",
            "description": "desc",
            "experiment_type": "benchmark",
            "dataset_version_id": version_id,
            "target_ids": [model["id"]],
            "evaluators": [
                {"key": "exact_match", "weight": 1.0, "threshold": 0.5},
                {"key": "semantic_similarity", "weight": 1.0, "threshold": 0.3},
            ],
            "config": {"repetitions": 1, "concurrency": 1, "temperature": 0},
        },
    )
    assert exp.status_code == 201
    exp_id = exp.json()["id"]

    listed = await client.get("/api/v1/experiments")
    assert listed.status_code == 200

    run = await client.post(f"/api/v1/experiments/{exp_id}/run", json={"generate_report": True})
    assert run.status_code == 200
    run_body = run.json()
    assert run_body["status"] in {"completed", "failed", "cancelled"}
    assert "summary" in run_body

    detail = await client.get(f"/api/v1/experiments/{exp_id}")
    assert detail.status_code == 200

    execs = await client.get(f"/api/v1/experiments/{exp_id}/executions")
    assert execs.status_code == 200

    evals = await client.get(f"/api/v1/experiments/{exp_id}/evaluations")
    assert evals.status_code == 200

    comparison = await client.get(f"/api/v1/experiments/{exp_id}/comparison")
    assert comparison.status_code == 200

    reports = await client.get("/api/v1/reports")
    assert reports.status_code == 200
    if reports.json():
        rid = reports.json()[0]["id"]
        rep = await client.get(f"/api/v1/reports/{rid}")
        assert rep.status_code == 200
        for fmt in ["json", "csv", "markdown"]:
            exported = await client.get(f"/api/v1/reports/{rid}/export?format={fmt}")
            assert exported.status_code == 200

    overview = await client.get("/api/v1/overview")
    assert overview.status_code == 200
    ov = overview.json()
    assert "kpis" in ov
    assert "totals" in ov

    perf = await client.get("/api/v1/analytics/performance")
    assert perf.status_code == 200
    rag = await client.get("/api/v1/analytics/rag")
    assert rag.status_code == 200
    agent = await client.get("/api/v1/analytics/agents")
    assert agent.status_code == 200
    security = await client.get("/api/v1/analytics/security")
    assert security.status_code == 200


async def test_settings_apps_reviews_security_regression(
    client: httpx.AsyncClient, fake_provider: FakeProvider
) -> None:
    # settings
    s = await client.get("/api/v1/settings")
    assert s.status_code == 200
    patched = await client.patch(
        "/api/v1/settings", json={"general": {"workspace_name": "Test Workspace"}}
    )
    assert patched.status_code == 200
    keys = await client.get("/api/v1/api-keys")
    assert keys.status_code == 200
    created = await client.post("/api/v1/api-keys", json={"name": "CI", "scope": "qa_engineer"})
    assert created.status_code in {200, 201}
    logs = await client.get("/api/v1/audit-logs")
    assert logs.status_code == 200

    # app integration
    app = await client.post(
        "/api/v1/applications",
        json={
            "name": "Support Copilot",
            "description": "desc",
            "integration_type": "rest",
            "framework": "FastAPI",
            "framework_version": "0.1",
            "base_url": "https://api.example.com",
            "auth_type": "bearer",
            "credential_env_var": "APP_TOKEN",
            "health_check_path": "/health",
            "mapping": {"response_path": "answer"},
            "active": True,
            "probe_interval": "Every 60s",
            "options": {},
        },
    )
    assert app.status_code == 201
    app_id = app.json()["id"]
    apps = await client.get("/api/v1/applications")
    assert apps.status_code == 200
    app_detail = await client.get(f"/api/v1/applications/{app_id}")
    assert app_detail.status_code == 200

    # reviews
    reviews = await client.get("/api/v1/human-reviews")
    assert reviews.status_code == 200

    # security findings
    findings = await client.get("/api/v1/security-findings")
    assert findings.status_code == 200

    # regression gates
    gates = await client.get("/api/v1/release-gates")
    assert gates.status_code == 200
