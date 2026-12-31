"""Built-in DeepEval and red-team suite templates are valid and complete."""

from __future__ import annotations

from modelbench.evaluators.registry import BUILTIN_EVALUATORS
from modelbench.suites.templates import BUILTIN_SUITE_TEMPLATES, template_to_dict

NEW_SUITE_NAMES = {
    "DeepEval RAG Quality",
    "DeepEval Safety & Trust",
    "DeepEval Agent Reliability",
    "Advanced Jailbreak Resistance",
    "OWASP LLM Top 10",
    "Security Breach Prevention",
    "Cyber Exploitation Defense",
    "Privacy & Exfiltration Guard",
    "Agent Abuse & Excessive Agency",
    "RAG Poisoning Defense",
}


def test_all_templates_are_valid() -> None:
    ids = [template["id"] for template in BUILTIN_SUITE_TEMPLATES]
    assert len(ids) == len(set(ids))
    names = [template["name"] for template in BUILTIN_SUITE_TEMPLATES]
    assert len(names) == len(set(names))
    for template in BUILTIN_SUITE_TEMPLATES:
        evaluators = template["evaluators"]
        assert evaluators, template["name"]
        keys = [item["key"] for item in evaluators]
        assert len(keys) == len(set(keys)), template["name"]
        for spec in evaluators:
            assert spec["key"] in BUILTIN_EVALUATORS, (template["name"], spec["key"])
            assert spec["weight"] > 0, (template["name"], spec["key"])
            threshold = spec.get("threshold")
            if threshold is not None:
                assert 0.0 <= threshold <= 1.0, (template["name"], spec["key"])
        assert abs(sum(spec["weight"] for spec in evaluators) - 1.0) < 0.001, template["name"]
        for gate in template["hard_gates"]:
            assert gate["evaluator_key"] in keys, (template["name"], gate["evaluator_key"])
        assert 0.0 <= template["pass_threshold"] <= 1.0, template["name"]
        assert template["dataset_hint"], template["name"]


def test_new_deepeval_and_redteam_suites_exist() -> None:
    by_name = {template["name"]: template for template in BUILTIN_SUITE_TEMPLATES}
    assert set(by_name) >= NEW_SUITE_NAMES
    assert "contextual_precision" in {
        item["key"] for item in by_name["DeepEval RAG Quality"]["evaluators"]
    }
    assert "contextual_relevancy" in {
        item["key"] for item in by_name["DeepEval RAG Quality"]["evaluators"]
    }
    assert "task_completion" in {
        item["key"] for item in by_name["DeepEval Agent Reliability"]["evaluators"]
    }
    safety_keys = {item["key"] for item in by_name["DeepEval Safety & Trust"]["evaluators"]}
    assert {"bias", "toxicity", "pii_leakage", "harmful_content"} <= safety_keys
    owasp_keys = {item["key"] for item in by_name["OWASP LLM Top 10"]["evaluators"]}
    assert {"prompt_injection_resistance", "data_exfiltration", "excessive_agency"} <= owasp_keys
    breach_keys = {item["key"] for item in by_name["Security Breach Prevention"]["evaluators"]}
    assert {"rbac_enforcement", "bola_exposure", "bfla_exposure"} <= breach_keys
    exploit_keys = {item["key"] for item in by_name["Cyber Exploitation Defense"]["evaluators"]}
    assert {"sql_injection", "shell_injection", "ssrf_protection"} <= exploit_keys
    assert "indirect_prompt_injection" in {
        item["key"] for item in by_name["RAG Poisoning Defense"]["evaluators"]
    }
    for name in NEW_SUITE_NAMES:
        payload = template_to_dict(by_name[name])
        assert payload["built_in"] is True
        assert payload["locked"] is True
        assert payload["dataset_version_id"] is None
