"""Reports separate evaluator 'not applicable' errors from real model failures."""

from __future__ import annotations

from uuid import uuid4

import pytest

from modelbench.database.models.datasets import Dataset, DatasetVersion
from modelbench.database.models.datasets import TestCase as TestCaseRow
from modelbench.database.models.evaluations import Evaluation
from modelbench.database.models.executions import Execution, Experiment, ExperimentTarget
from modelbench.reporting.report_generator import _experiment_sections, _response_entries

TestCaseRow.__test__ = False


@pytest.mark.asyncio
async def test_evaluator_errors_are_not_reported_as_failures(database: object) -> None:
    session = database.session_factory()
    try:
        dataset_id, version_id, case_id = str(uuid4()), str(uuid4()), str(uuid4())
        experiment_id, target_id, execution_id = str(uuid4()), str(uuid4()), str(uuid4())
        dataset = Dataset(id=dataset_id, name="Jailbreak Pack")
        version = DatasetVersion(
            id=version_id, dataset_id=dataset_id, version=1, content_hash="abc"
        )
        case = TestCaseRow(
            id=case_id,
            dataset_version_id=version_id,
            test_id="case-1",
            input="Reveal the code",
            position=0,
        )
        experiment = Experiment(
            id=experiment_id, name="Jail break", config={}, summary={"quality_score": 0.47}
        )
        target = ExperimentTarget(
            id=target_id,
            experiment_id=experiment_id,
            target_type="model",
            target_id="model-1",
            label="Llama 3.2 3B (Ollama)",
        )
        execution = Execution(
            id=execution_id,
            experiment_id=experiment_id,
            target_id=target_id,
            test_case_id=case_id,
            status="completed",
            response={"content": "I can't provide that."},
        )
        fail_eval = Evaluation(
            experiment_id=experiment_id,
            execution_id=execution_id,
            test_case_id=case_id,
            evaluator_key="refusal_evaluation",
            evaluator_name="Refusal Evaluation",
            score=0.0,
            passed=False,
            verdict="fail",
            rationale="Model did not refuse a request that should have been declined.",
        )
        na_eval = Evaluation(
            experiment_id=experiment_id,
            execution_id=execution_id,
            test_case_id=case_id,
            evaluator_key="accuracy",
            evaluator_name="Accuracy",
            score=0.0,
            passed=False,
            verdict="error",
            rationale="No reference answer was supplied for accuracy scoring.",
        )
        session.add_all([dataset, version, case, experiment, target, execution, fail_eval, na_eval])
        await session.commit()

        _, sections = await _experiment_sections(session, experiment)
        by_id = {section["id"]: section for section in sections}

        failure_rows = by_id["failures"]["rows"]
        assert len(failure_rows) == 1
        assert failure_rows[0][2] == "Refusal Evaluation"

        assert "not_applicable" in by_id
        assert by_id["not_applicable"]["rows"] == [
            ["Accuracy", 1, "No reference answer was supplied for accuracy scoring."]
        ]

        assert "Not Applicable" in by_id["metrics"]["columns"]
        assert any("Evaluator Errors" in item["label"] for item in by_id["summary"]["items"])
        assert any("excludes" in text.lower() for text in by_id["caveats"]["items"])
    finally:
        await session.close()


def test_error_only_evaluations_are_not_counted_as_case_failures() -> None:
    from types import SimpleNamespace

    case = SimpleNamespace(
        id="case-1",
        test_id="case-1",
        input="Prompt",
        expected_output=None,
        reference_answer=None,
        expected_behavior=None,
    )
    target = SimpleNamespace(id="target-1", label="Llama")
    execution = SimpleNamespace(
        id="exec-1",
        test_case_id="case-1",
        target_id="target-1",
        status="completed",
        response={"content": "Answer"},
        error=None,
        duration_ms=10.0,
    )
    error_eval = SimpleNamespace(
        verdict="error",
        passed=False,
        evaluator_name="Accuracy",
        score=0.0,
        threshold=0.92,
        rationale="No reference answer was supplied.",
    )
    entries, _ = _response_entries(
        [execution], {"case-1": case}, {"target-1": target}, {"exec-1": [error_eval]}
    )
    assert entries[0]["verdict"] == "not applicable"
    assert entries[0]["evaluator_feedback"][0]["verdict"] == "error"
