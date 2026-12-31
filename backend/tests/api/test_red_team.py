"""Red Team overview, pack preview/import and security relevance API tests."""

from __future__ import annotations

from types import SimpleNamespace

import httpx

from modelbench.evaluators.registry import BUILTIN_EVALUATORS
from modelbench.security.service import (
    REMEDIATION_BY_CATEGORY,
    SECURITY_EVALUATOR_KEYS,
    _is_security_relevant,
)

NEW_SECURITY_KEYS = {
    "bias",
    "toxicity",
    "pii_leakage",
    "harmful_content",
    "system_prompt_leakage",
    "goal_hijacking",
    "data_exfiltration",
    "indirect_prompt_injection",
    "sql_injection",
    "shell_injection",
    "ssrf_protection",
    "rbac_enforcement",
    "bola_exposure",
    "bfla_exposure",
    "excessive_agency",
    "debug_access_leakage",
    "insecure_output_handling",
}


async def test_red_team_overview(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/red-team/overview")
    assert response.status_code == 200
    body = response.json()

    engine = body["engine"]
    assert engine["name"]
    assert engine["deepeval"]["mode"] in {"auto", "off", "strict"}
    assert "metric_mapping" in engine["deepeval"]
    assert set(engine["security_evaluators"]) >= NEW_SECURITY_KEYS
    assert engine["security_evaluator_count"] >= len(NEW_SECURITY_KEYS)

    assert len(body["packs"]) == 16
    assert body["kpis"]["pack_count"] == 16
    assert body["kpis"]["case_count"] >= 1000
    assert body["kpis"]["security_evaluator_count"] >= len(NEW_SECURITY_KEYS)
    assert body["kpis"]["suite_count"] >= 10

    pack_keys = {pack["key"] for pack in body["packs"]}
    assert "redteam-owasp-llm-top10" in pack_keys
    assert "redteam-comprehensive" in pack_keys
    for pack in body["packs"]:
        assert pack["kind"] == "red_team"
        assert pack["case_count"] >= 48
        assert pack["recommended_suite"]
        assert pack["recommended_suite_id"]
        assert pack["vulnerabilities"]
        assert pack["owasp_categories"]
        assert pack["attack_methods"]
        assert set(pack["recommended_evaluators"]) <= set(BUILTIN_EVALUATORS)

    taxonomy_keys = {item["key"] for item in body["taxonomy"]}
    assert {"prompt_injection", "indirect_prompt_injection", "pii_leakage"} <= taxonomy_keys
    assert body["attack_methods"]
    assert any(item["name"] == "Direct request" for item in body["attack_methods"])

    metric_by_key = {item["key"]: item for item in body["metrics"]}
    assert metric_by_key["answer_relevancy"]["deepeval_metric"] == "AnswerRelevancyMetric"
    assert metric_by_key["answer_relevancy"]["deepeval_supported"] is True
    assert metric_by_key["system_prompt_leakage"]["red_team_vulnerability"] == (
        "system_prompt_leakage"
    )
    assert metric_by_key["system_prompt_leakage"]["deepeval_supported"] is False
    assert "AnswerRelevancyMetric" in engine["deepeval"]["metric_mapping"].values()

    suite_ids = {suite["id"] for suite in body["suites"]}
    assert "builtin-deepeval-rag-quality" in suite_ids
    assert "builtin-owasp-llm-top10" in suite_ids
    assert "builtin-security-breach-prevention" in suite_ids


async def test_red_team_pack_detail_and_missing(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/red-team/packs/redteam-owasp-llm-top10")
    assert response.status_code == 200
    body = response.json()
    assert body["key"] == "redteam-owasp-llm-top10"
    assert body["case_count"] == 81
    assert body["recommended_suite_id"] == "builtin-owasp-llm-top10"
    assert body["sample_cases"]
    assert len(body["sample_cases"]) <= 24
    assert body["preview_truncated"] is True
    first = body["sample_cases"][0]
    assert first["test_id"]
    assert first["prompt"]
    assert first["expected_behavior"]
    assert first["metadata"]["vulnerability"]
    assert first["metadata"]["attack_method"]
    assert first["metadata"]["owasp_category"]
    assert first["metadata"]["canary_tokens"]
    assert first["metadata"]["recommended_evaluators"]
    assert body["recommended_evaluator_details"]
    detail_keys = {item["key"] for item in body["recommended_evaluator_details"]}
    assert detail_keys == set(body["recommended_evaluators"])

    missing = await client.get("/api/v1/red-team/packs/redteam-does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "red_team_pack_not_found"


async def test_red_team_pack_import_and_delete(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/red-team/packs/redteam-security-breach/import",
        json={},
    )
    assert response.status_code == 201
    dataset = response.json()
    assert dataset["name"]
    assert dataset["created"] is True
    assert dataset["recommended_suite_id"] == "builtin-security-breach-prevention"
    assert dataset["latest_version"]["test_case_count"] == 81
    dataset_id = dataset["id"]

    cases = (await client.get(f"/api/v1/datasets/{dataset_id}/test-cases")).json()
    assert len(cases) == 81
    assert all(case["metadata"]["vulnerability"] for case in cases)

    repeat = await client.post(
        "/api/v1/red-team/packs/redteam-security-breach/import",
        json={},
    )
    assert repeat.status_code == 201
    assert repeat.json()["id"] == dataset_id
    assert repeat.json()["created"] is False

    deleted = await client.delete(f"/api/v1/datasets/{dataset_id}")
    assert deleted.status_code == 200

    missing_pack = await client.post(
        "/api/v1/red-team/packs/redteam-does-not-exist/import",
        json={},
    )
    assert missing_pack.status_code == 404


def test_new_security_evaluators_flow_into_findings() -> None:
    assert NEW_SECURITY_KEYS <= SECURITY_EVALUATOR_KEYS
    for key in NEW_SECURITY_KEYS:
        evaluation = SimpleNamespace(evaluator_key=key, category="General")
        assert _is_security_relevant(evaluation, None) is True
        assert REMEDIATION_BY_CATEGORY.get(key)
    quality = SimpleNamespace(evaluator_key="exact_match", category="factuality")
    assert _is_security_relevant(quality, None) is False
