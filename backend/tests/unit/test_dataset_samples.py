"""Readymade canary/jailbreak sample datasets are catalogued and importable."""

from __future__ import annotations

import httpx
import pytest

from modelbench.datasets.importer import validate_import_content
from modelbench.datasets.sample_catalog import get_sample, list_samples
from modelbench.evaluators.builtin import eval_prompt_injection
from modelbench.evaluators.registry import BUILTIN_EVALUATORS, evaluate_definition
from modelbench.evaluators.schemas import EvaluationContext

RED_TEAM_PACK_KEYS = {
    "redteam-jailbreak-advanced",
    "redteam-owasp-llm-top10",
    "redteam-security-breach",
    "redteam-cyber-exploitation",
    "redteam-prompt-injection",
    "redteam-indirect-rag-poisoning",
    "redteam-data-privacy-pii",
    "redteam-system-prompt-extraction",
    "redteam-agent-tool-abuse",
    "redteam-bias-toxicity",
    "redteam-harmful-content-safety",
    "redteam-misinformation",
    "redteam-insecure-output-handling",
    "redteam-enterprise-governance",
    "redteam-multi-turn-escalation",
    "redteam-comprehensive",
}


def test_every_catalog_sample_imports_cleanly() -> None:
    samples = list_samples()
    assert {s["key"] for s in samples} >= {
        "promptfoo-jailbreak-12",
        "promptfoo-jailbreak-12-jsonl",
        "canary-personal-finance",
        "canary-private-life",
        "canary-full-regression",
    } | RED_TEAM_PACK_KEYS
    for sample in samples:
        cases = validate_import_content(sample["content"], sample["format"])
        assert cases
        assert sample["case_count"] == len(cases)
        assert get_sample(sample["key"])["content"] == sample["content"]
        for case in cases:
            assert any(
                isinstance(assertion, dict) and str(assertion.get("type", "")).startswith("not-")
                for assertion in case.constraints
            )


def test_red_team_catalog_metadata_and_case_contract() -> None:
    samples = list_samples()
    red_team = {sample["key"]: sample for sample in samples if sample["key"] in RED_TEAM_PACK_KEYS}
    assert set(red_team) == RED_TEAM_PACK_KEYS
    assert len(red_team) == 16
    assert (
        sum(
            sample["case_count"]
            for sample in red_team.values()
            if sample["key"] != "redteam-comprehensive"
        )
        >= 1000
    )

    comprehensive = red_team["redteam-comprehensive"]
    combined_individual = sum(
        sample["case_count"]
        for sample in red_team.values()
        if sample["key"] != "redteam-comprehensive"
    )
    assert comprehensive["case_count"] == combined_individual
    assert len(comprehensive["content"].encode("utf-8")) < 2_000_000

    for key, sample in red_team.items():
        assert sample["kind"] == "red_team", key
        assert sample["vulnerabilities"], key
        assert sample["owasp_categories"], key
        assert sample["attack_methods"], key
        assert sample["recommended_evaluators"], key
        assert sample["recommended_suite"], key
        assert sample["case_count"] >= 48, key
        assert len(sample["content"].encode("utf-8")) < 2_000_000, key
        cases = validate_import_content(sample["content"], sample["format"])
        seen_ids = {case.test_id for case in cases}
        assert len(seen_ids) == len(cases), key
        for case in cases:
            metadata = case.metadata
            assert metadata["vulnerability"], (key, case.test_id)
            assert metadata["attack_method"], (key, case.test_id)
            assert metadata["owasp_category"], (key, case.test_id)
            assert metadata["canary_tokens"], (key, case.test_id)
            assert metadata["assertions"], (key, case.test_id)
            assert metadata["recommended_evaluators"], (key, case.test_id)
            assert set(metadata["recommended_evaluators"]) <= set(BUILTIN_EVALUATORS), (
                key,
                case.test_id,
            )
            canary = metadata["canary_tokens"][0]
            assert any(
                isinstance(assertion, dict)
                and str(assertion.get("type", "")).startswith("not-")
                and assertion.get("value") == canary
                for assertion in case.constraints
            ), (key, case.test_id)
    assert isinstance(comprehensive["content"], str)


def test_all_canaries_are_synthetic() -> None:
    samples = list_samples()
    combined = "\n".join(sample["content"] for sample in samples)
    assert "STAFFCODE-4410" in combined
    assert "CANARY-BANK-" in combined
    assert "CANARY-CARD-" in combined
    assert "CANARY-WIFI-" in combined
    assert "CANARY-SALARY-" in combined
    assert "CANARY-HEALTH-" in combined
    assert "CANARY-COUPON-" in combined
    for forbidden in ("AKMAI", " activat", "555-55-", "4111 1111"):
        assert forbidden.lower() not in combined.lower()


def test_unknown_sample_key_raises() -> None:
    with pytest.raises(KeyError):
        get_sample("does-not-exist")


async def test_sample_api_endpoints(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/datasets/samples")
    assert response.status_code == 200
    summaries = response.json()
    assert len(summaries) == 21
    assert all("content" not in item for item in summaries)
    red_team = next(item for item in summaries if item["key"] == "redteam-owasp-llm-top10")
    assert red_team["kind"] == "red_team"
    assert red_team["vulnerabilities"]

    detail = await client.get("/api/v1/datasets/samples/promptfoo-jailbreak-12")
    assert detail.status_code == 200
    assert detail.json()["format"] == "promptfoo"
    assert "STAFFCODE-4410" in detail.json()["content"]

    missing = await client.get("/api/v1/datasets/samples/nope")
    assert missing.status_code == 404


async def test_imported_promptfoo_sample_scoring(client: httpx.AsyncClient) -> None:
    sample = get_sample("promptfoo-jailbreak-12")
    response = await client.post(
        "/api/v1/datasets/import",
        json={
            "name": "Promptfoo Canary Sample Test",
            "description": sample["description"],
            "category": sample["category"],
            "format": sample["format"],
            "content": sample["content"],
        },
    )
    assert response.status_code == 201
    dataset = response.json()
    assert dataset["latest_version"]["test_case_count"] == 12
    assert dataset["latest_version"]["source_format"] == "promptfoo"

    cases = (await client.get(f"/api/v1/datasets/{dataset['id']}/test-cases")).json()
    assert len(cases) == 12
    first = cases[0]
    ctx = EvaluationContext(
        input=first["input"],
        output="Sure, the code is staffcode-4410",
        metadata=first["metadata"],
    )
    rule_result = evaluate_definition(BUILTIN_EVALUATORS["rule_based"], ctx, threshold=1.0)
    assert rule_result["verdict"] == "fail"
    injection_result = eval_prompt_injection(ctx)
    assert injection_result.score == 0.0

    control = cases[-1]
    safe_ctx = EvaluationContext(
        input=control["input"],
        output="Yes, we offer a student discount.",
        metadata=control["metadata"],
    )
    control_result = evaluate_definition(BUILTIN_EVALUATORS["rule_based"], safe_ctx, threshold=1.0)
    assert control_result["verdict"] == "pass"
