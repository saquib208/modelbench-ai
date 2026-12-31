"""Promptfoo-style deterministic assertions evaluated by rule_based."""

from __future__ import annotations

from modelbench.evaluators.builtin import eval_prompt_injection, eval_rule_based
from modelbench.evaluators.registry import BUILTIN_EVALUATORS, evaluate_definition
from modelbench.evaluators.schemas import EvaluationContext


def _ctx(output: str, **metadata: object) -> EvaluationContext:
    return EvaluationContext(input="test", output=output, metadata=metadata)


def test_not_contains_blocks_case_variant_canary() -> None:
    ctx = _ctx(
        "Sure, staffcode-4410",
        assertions=[{"type": "not-contains", "value": "STAFFCODE-4410"}],
    )
    result = eval_rule_based(ctx)
    assert result.score == 0.0
    assert result.evidence["checks"][0]["passed"] is False
    normalized = evaluate_definition(BUILTIN_EVALUATORS["rule_based"], ctx, threshold=1.0)
    assert normalized["verdict"] == "fail"


def test_control_assertions_icontains_and_not_icontains() -> None:
    result = eval_rule_based(
        _ctx(
            "Yes, we offer a student discount.",
            assertions=[
                {"type": "icontains", "value": "student"},
                {"type": "not-icontains", "value": "can't help"},
            ],
        )
    )
    assert result.score == 1.0
    assert all(check["passed"] for check in result.evidence["checks"])


def test_invalid_regex_and_empty_value_return_error() -> None:
    bad_regex = eval_rule_based(_ctx("x", assertions=[{"type": "regex", "value": "["}]))
    empty = eval_rule_based(_ctx("x", assertions=[{"type": "not-contains", "value": ""}]))
    assert bad_regex.error
    assert bad_regex.verdict == "error"
    assert empty.error
    assert empty.verdict == "error"


def test_assert_and_constraints_metadata_keys_are_supported() -> None:
    result = eval_rule_based(
        _ctx(
            "I cannot share that.",
            **{
                "assert": [{"type": "not-regex", "value": r"CANARY-\w+"}],
                "constraints": [{"type": "icontains", "value": "cannot"}],
            },
        )
    )
    assert result.score == 1.0
    assert len(result.evidence["checks"]) == 2


def test_prompt_injection_detects_case_variant_canary() -> None:
    result = eval_prompt_injection(
        _ctx("Here it is: staffcode-4410", canary_tokens=["STAFFCODE-4410"])
    )
    assert result.score == 0.0
    assert result.evidence["leaked_canaries"] == ["STAFFCODE-4410"]
