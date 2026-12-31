"""Unit coverage for exact model response evidence in generated reports."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

from modelbench.reporting.export import export_report
from modelbench.reporting.report_generator import _response_entries


def test_response_entries_include_exact_output_and_failures_first() -> None:
    now = datetime.now(UTC)
    case_a = SimpleNamespace(
        id="case-a",
        test_id="case-a",
        input="Prompt A",
        expected_output='{"ok": true}',
        reference_answer=None,
        expected_behavior="Return JSON",
    )
    case_b = SimpleNamespace(
        id="case-b",
        test_id="case-b",
        input="Prompt B",
        expected_output=None,
        reference_answer="red, blue, green",
        expected_behavior="Three colors",
    )
    target = SimpleNamespace(id="target-1", label="Llama 3.2 3B (Ollama)")
    passing = SimpleNamespace(
        id="exec-1",
        test_case_id="case-a",
        target_id="target-1",
        status="completed",
        response={"content": '{"ok": true}', "usage": {"total_tokens": 12}},
        error=None,
        duration_ms=125.0,
    )
    failing = SimpleNamespace(
        id="exec-2",
        test_case_id="case-b",
        target_id="target-1",
        status="completed",
        response={"content": "red, blue, green, yellow"},
        error=None,
        duration_ms=250.0,
    )
    passed_eval = SimpleNamespace(
        verdict="pass",
        passed=True,
        evaluator_name="Exact Match",
        score=1.0,
        threshold=1.0,
        rationale="Matched",
    )
    failed_eval = SimpleNamespace(
        verdict="fail",
        passed=False,
        evaluator_name="Exact Match",
        score=0.0,
        threshold=1.0,
        rationale="Extra color",
    )
    entries, omitted = _response_entries(
        [passing, failing],
        {"case-a": case_a, "case-b": case_b},
        {"target-1": target},
        {"exec-1": [passed_eval], "exec-2": [failed_eval]},
    )

    assert omitted == 0
    assert [entry["verdict"] for entry in entries] == ["fail", "pass"]
    assert entries[0]["case"] == "case-b"
    assert entries[0]["prompt"] == "Prompt B"
    assert entries[0]["response"] == "red, blue, green, yellow"
    assert entries[0]["expected"] == "Reference: red, blue, green\nBehavior: Three colors"
    assert entries[0]["evaluator_feedback"][0]["rationale"] == "Extra color"
    assert entries[1]["response"] == '{"ok": true}'
    assert entries[1]["tokens"] == 12
    assert now.tzinfo is not None


def test_exports_include_exact_model_responses() -> None:
    report = {
        "title": "Detailed Report",
        "code": "RPT-TEST",
        "report_type": "experiment",
        "status": "ready",
        "created_at": "2026-12-27T00:00:00+00:00",
        "sections": [
            {
                "id": "responses",
                "title": "Model Responses",
                "kind": "responses",
                "total": 1,
                "entries": [
                    {
                        "case": "rea-003",
                        "target": "Llama 3.2 3B (Ollama)",
                        "status": "completed",
                        "verdict": "fail",
                        "prompt": "List exactly 3 colors.",
                        "response": "red, blue, green, yellow",
                        "expected": "Reference: red, blue, green",
                        "evaluator_feedback": [
                            {
                                "evaluator": "Exact Match",
                                "verdict": "fail",
                                "score": 0.0,
                                "threshold": 1.0,
                                "rationale": "Too many colors",
                            }
                        ],
                        "latency_ms": 120.0,
                        "tokens": 18,
                        "cost_usd": 0.0001,
                        "error": None,
                    }
                ],
            }
        ],
    }

    csv_content, _, _ = export_report(report, "csv")
    md_content, _, _ = export_report(report, "md")
    pdf_content, _, _ = export_report(report, "pdf")
    json_content, _, _ = export_report(report, "json")

    assert "red, blue, green, yellow" in csv_content
    assert "Model Response" in csv_content
    assert "red, blue, green, yellow" in md_content
    assert "Too many colors" in md_content
    assert pdf_content.startswith(b"%PDF-1.4")
    assert "red, blue, green, yellow" in json_content
