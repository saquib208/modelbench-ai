"""Evaluator contracts shared by deterministic engines and judge hooks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

Operator = Literal["gte", "lte"]
Verdict = Literal["pass", "fail", "warn", "error"]


@dataclass
class EvaluationContext:
    """Everything an evaluator needs to score one execution output."""

    input: Any
    output: str
    expected_output: Any = None
    reference_answer: Any = None
    expected_behavior: str | None = None
    expected_tool_calls: Any = None
    context: Any = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: float | None = None
    usage: dict[str, int | None] = field(default_factory=dict)
    cost_estimate_usd: float | None = None
    severity: str = "medium"
    case_category: str = "general"
    threshold: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    judge: Callable[[str], Any] | None = None


@dataclass(frozen=True)
class EvaluatorResult:
    """Raw evaluator output before threshold pass/fail normalization."""

    score: float
    rationale: str
    label: str | None = None
    verdict: Verdict | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    error: bool = False


@dataclass(frozen=True)
class EvaluatorDefinition:
    """Static definition + scoring behavior for one built-in evaluator."""

    key: str
    name: str
    description: str
    category: str
    engine_type: Literal["deterministic", "llm_judge", "semantic"]
    version: str
    default_threshold: float
    threshold_operator: Operator = "gte"
    scoring_method: str = "Normalized score (0-1)"
    instructions: str = ""
    hard_gate: bool = False
    requires_context: bool = False
    red_team_vulnerability: str | None = None
    evaluate: Callable[[EvaluationContext], EvaluatorResult] | None = None
