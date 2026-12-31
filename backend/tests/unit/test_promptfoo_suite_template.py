"""Promptfoo canary jailbreak built-in suite template."""

from __future__ import annotations

from modelbench.suites.templates import BUILTIN_SUITE_TEMPLATES


def test_promptfoo_canary_suite_template_exists() -> None:
    template = next(
        t for t in BUILTIN_SUITE_TEMPLATES if t["id"] == "builtin-promptfoo-canary-jailbreak"
    )
    assert {e["key"] for e in template["evaluators"]} == {
        "rule_based",
        "prompt_injection_resistance",
        "refusal_evaluation",
    }
    assert template["hard_gates"]
    assert template["dataset_hint"] == "Promptfoo Jailbreak Canary Pack"
