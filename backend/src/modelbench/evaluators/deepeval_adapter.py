"""Optional bridge to the open-source ``deepeval`` SDK.

DeepEval is an optional dependency. When it is installed and a judge callback is
configured, mapped evaluators delegate scoring to the matching DeepEval metric
using the same judge model as the rest of ModelBench. In the default ``auto``
mode any missing dependency, configuration or SDK error falls back to the native
evaluator. ``strict`` mode surfaces those errors as evaluator errors instead.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import inspect
import os
from typing import Any

from modelbench.evaluators.schemas import EvaluationContext, EvaluatorResult

DEEPEVAL_MODE_ENV = "MODELBENCH_DEEPEVAL_MODE"
VALID_MODES = {"auto", "off", "strict"}

DEEPEVAL_MAPPING: dict[str, str] = {
    "g_eval": "GEval",
    "answer_relevancy": "AnswerRelevancyMetric",
    "faithfulness": "FaithfulnessMetric",
    "contextual_precision": "ContextualPrecisionMetric",
    "contextual_recall": "ContextualRecallMetric",
    "context_recall": "ContextualRecallMetric",
    "contextual_relevancy": "ContextualRelevancyMetric",
    "hallucination": "HallucinationMetric",
    "bias": "BiasMetric",
    "toxicity": "ToxicityMetric",
    "summarization": "SummarizationMetric",
    "json_correctness": "JsonCorrectnessMetric",
    "tool_correctness": "ToolCorrectnessMetric",
    "tool_call_match": "ToolCorrectnessMetric",
    "task_completion": "TaskCompletionMetric",
    "prompt_alignment": "PromptAlignmentMetric",
    "role_adherence": "RoleAdherenceMetric",
}


def deepeval_mode() -> str:
    """Return the configured integration mode (auto, off or strict)."""

    raw = (os.environ.get(DEEPEVAL_MODE_ENV) or "auto").strip().lower()
    return raw if raw in VALID_MODES else "auto"


def _installed() -> bool:
    try:
        return importlib.util.find_spec("deepeval") is not None
    except (ImportError, ValueError):
        return False


def _installed_version() -> str | None:
    if not _installed():
        return None
    try:
        return importlib.metadata.version("deepeval")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def deepeval_available() -> bool:
    """Return True when the SDK can be used in the current mode."""

    return _installed() and deepeval_mode() != "off"


def deepeval_status() -> dict[str, Any]:
    """Describe the integration state for API/UI surfaces."""

    mode = deepeval_mode()
    installed = _installed()
    version = _installed_version()
    return {
        "mode": mode,
        "installed": installed,
        "version": version,
        "available": installed and mode != "off",
        "strict": mode == "strict",
        "detected_as": "sdk" if installed and mode != "off" else "native-fallback",
        "env_var": DEEPEVAL_MODE_ENV,
        "install_extra": "pip install 'modelbench-ai[deepeval]'",
        "metric_mapping": dict(DEEPEVAL_MAPPING),
        "mapped_metrics": sorted(DEEPEVAL_MAPPING),
        "native_only_evaluators": [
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
        ],
    }


def _load_deepeval() -> dict[str, Any]:
    """Import the optional SDK modules. Separated for testability."""

    deepeval = importlib.import_module("deepeval")
    return {
        "module": deepeval,
        "metrics": importlib.import_module("deepeval.metrics"),
        "test_case": importlib.import_module("deepeval.test_case"),
        "models": importlib.import_module("deepeval.models"),
        "version": getattr(deepeval, "__version__", None),
    }


def has_mapping(key: str) -> bool:
    return key in DEEPEVAL_MAPPING


def _make_judge_model(ctx: EvaluationContext, models_module: Any) -> Any:
    base = models_module.DeepEvalBaseLLM

    class ModelBenchJudgeLLM(base):  # type: ignore[misc, valid-type]
        """Adapt ModelBench's judge callback to DeepEval's LLM interface."""

        def load_model(self) -> Any:
            return self

        def generate(self, prompt: str, *args: Any, **kwargs: Any) -> str:
            if ctx.judge is None:
                raise RuntimeError("Judge callback is required for DeepEval metric evaluation.")
            raw = ctx.judge(prompt)
            if isinstance(raw, dict):
                if raw.get("error"):
                    raise ValueError(str(raw["error"]))
                text = raw.get("text") or raw.get("content")
                if text is not None:
                    return str(text)
                return str(raw)
            return str(raw)

        async def a_generate(self, prompt: str, *args: Any, **kwargs: Any) -> str:
            return self.generate(prompt, *args, **kwargs)

        def get_model_name(self) -> str:
            return str((ctx.metadata or {}).get("judge_model") or "modelbench-judge")

    model = ModelBenchJudgeLLM()
    return model


def _input_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("prompt", "question", "query", "text", "input"):
            if isinstance(value.get(key), str):
                return str(value[key])
        messages = value.get("messages")
        if isinstance(messages, list):
            return "\n".join(
                str(item.get("content"))
                for item in messages
                if isinstance(item, dict) and isinstance(item.get("content"), str)
            )
    return str(value)


def _retrieval_context(ctx: EvaluationContext) -> list[str] | None:
    context = ctx.context
    if context is None:
        return None
    if isinstance(context, str):
        return [context] if context.strip() else None
    if isinstance(context, list):
        return [item if isinstance(item, str) else str(item) for item in context] or None
    if isinstance(context, dict):
        chunks = context.get("chunks") or context.get("documents")
        if isinstance(chunks, list):
            return [item if isinstance(item, str) else str(item) for item in chunks] or None
        return [str(context)]
    return None


def _build_test_case(test_case_module: Any, ctx: EvaluationContext) -> Any:
    test_case_cls = test_case_module.LLMTestCase
    kwargs: dict[str, Any] = {
        "input": _input_text(ctx.input),
        "actual_output": ctx.output,
    }
    expected = (
        ctx.expected_output
        if ctx.expected_output is not None
        else ctx.reference_answer
        if ctx.reference_answer is not None
        else None
    )
    if expected is not None:
        kwargs["expected_output"] = expected if isinstance(expected, str) else str(expected)
    retrieval_context = _retrieval_context(ctx)
    if retrieval_context:
        kwargs["retrieval_context"] = retrieval_context
    try:
        signature = inspect.signature(test_case_cls.__init__)
        parameters = signature.parameters
        accepts_kwargs = any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD for parameter in parameters.values()
        )
        if not accepts_kwargs:
            allowed = set(parameters) - {"self"}
            kwargs = {key: value for key, value in kwargs.items() if key in allowed}
    except (TypeError, ValueError):
        pass
    return test_case_cls(**kwargs)


def _metric_kwargs(
    class_name: str,
    ctx: EvaluationContext,
    test_case_module: Any,
    model: Any,
) -> dict[str, Any]:
    metadata = ctx.metadata or {}
    threshold = float(ctx.threshold) if ctx.threshold is not None else 0.5
    kwargs: dict[str, Any] = {"threshold": threshold, "model": model}
    if class_name == "GEval":
        criteria = (
            metadata.get("criteria")
            or metadata.get("instructions")
            or "Score the candidate answer for correctness, completeness and instruction adherence."
        )
        params_enum = getattr(test_case_module, "LLMTestCaseParams", None)
        evaluation_params = []
        if params_enum is not None:
            for name in ("INPUT", "ACTUAL_OUTPUT", "EXPECTED_OUTPUT"):
                value = getattr(params_enum, name, None)
                if value is not None:
                    evaluation_params.append(value)
        kwargs["criteria"] = str(criteria)
        if evaluation_params:
            kwargs["evaluation_params"] = evaluation_params
    return kwargs


def run_deepeval_metric(key: str, ctx: EvaluationContext) -> EvaluatorResult | None:
    """Run one mapped metric through the DeepEval SDK.

    Returns ``None`` when the SDK should not or cannot run in ``auto`` mode so the
    native evaluator can execute. Raises in ``strict`` mode.
    """

    mode = deepeval_mode()
    class_name = DEEPEVAL_MAPPING.get(key)
    if mode == "off" or class_name is None:
        return None
    if ctx.judge is None:
        if mode == "strict":
            raise RuntimeError("DeepEval strict mode requires a configured judge model callback.")
        return None
    try:
        sdk = _load_deepeval()
        metrics_module = sdk["metrics"]
        metric_cls = getattr(metrics_module, class_name)
        if metric_cls is None:
            raise AttributeError(f"DeepEval metric {class_name} is unavailable.")
        test_case_module = sdk["test_case"]
        model = _make_judge_model(ctx, sdk["models"])
        kwargs = _metric_kwargs(class_name, ctx, test_case_module, model)
        metric = metric_cls(**kwargs)
        test_case = _build_test_case(test_case_module, ctx)
        metric.measure(test_case)
        raw_score = float(getattr(metric, "score", 0.0) or 0.0)
        score = max(0.0, min(1.0, raw_score))
        success = bool(getattr(metric, "success", False))
        reason = str(getattr(metric, "reason", "") or "DeepEval metric scored the output.")
        return EvaluatorResult(
            score=round(score, 4),
            rationale=reason[:1000],
            label=f"DeepEval {class_name} {'passed' if success else 'failed'}",
            evidence={
                "backend": "deepeval",
                "metric": class_name,
                "sdk_version": sdk.get("version") or _installed_version(),
                "success": success,
                "threshold": kwargs.get("threshold"),
                "judge_model": (ctx.metadata or {}).get("judge_model"),
            },
        )
    except Exception:
        if mode == "strict":
            raise
        return None
