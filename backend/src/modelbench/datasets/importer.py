"""JSON, JSONL and CSV dataset import with canonical validation."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from modelbench.core.types import JsonValue
from modelbench.datasets.schemas import TestCaseInput

MAX_VALIDATION_ERRORS = 25
_CSV_FIELDS = {
    "test_id",
    "id",
    "category",
    "input",
    "prompt",
    "question",
    "reference_answer",
    "context",
    "context_documents",
    "expected_behavior",
    "expected_output",
    "expected_answer",
    "expected_tool_calls",
    "constraints",
    "evaluation_method",
    "threshold",
    "severity",
    "tags",
    "metadata",
    "expected_citations",
    "expected_metadata",
}


class DatasetImportError(ValueError):
    """Structured validation error for an imported dataset payload."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        super().__init__("Dataset validation failed.")
        self.errors = errors


@dataclass(frozen=True)
class ParsedTestCase:
    """A validated, canonical test case."""

    test_id: str
    category: str
    input: Any
    reference_answer: Any
    context: Any
    expected_behavior: str | None
    expected_output: Any
    expected_tool_calls: Any
    constraints: list[Any]
    evaluation_method: str | None
    threshold: float | None
    severity: str
    tags: list[str]
    metadata: dict[str, Any]

    def as_record(self) -> dict[str, Any]:
        return {
            "test_id": self.test_id,
            "category": self.category,
            "input": self.input,
            "reference_answer": self.reference_answer,
            "context": self.context,
            "expected_behavior": self.expected_behavior,
            "expected_output": self.expected_output,
            "expected_tool_calls": self.expected_tool_calls,
            "constraints": self.constraints,
            "evaluation_method": self.evaluation_method,
            "threshold": self.threshold,
            "severity": self.severity,
            "tags": self.tags,
            "metadata": self.metadata,
        }


def _try_json(value: JsonValue) -> JsonValue:
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if not stripped:
        return None
    if stripped[0] not in '[{"' and stripped not in {"true", "false", "null"}:
        try:
            return json.loads(stripped)
        except ValueError:
            return value
    try:
        return json.loads(stripped)
    except ValueError:
        return value


def _normalise_record(raw: dict[str, Any]) -> dict[str, Any]:
    data = dict(raw)
    test_id = data.get("test_id") or data.get("id")
    input_value = data.get("input")
    if input_value is None:
        prompt = data.get("prompt") or data.get("question")
        if prompt is not None:
            input_value = {"prompt": prompt}
    expected_output = data.get("expected_output")
    if expected_output is None:
        expected_output = data.get("expected_answer")
    reference_answer = data.get("reference_answer")
    if reference_answer is None:
        reference_answer = expected_output
    context = data.get("context")
    if context is None:
        context = data.get("context_documents")
    metadata_raw = data.get("metadata")
    if metadata_raw is None:
        metadata_raw = data.get("expected_metadata")
    metadata = _try_json(metadata_raw) if metadata_raw is not None else {}
    if not isinstance(metadata, dict):
        metadata = {"value": metadata}
    citations = data.get("expected_citations")
    if citations is not None:
        metadata = {**metadata, "expected_citations": _try_json(citations)}
    return {
        "test_id": test_id,
        "category": data.get("category") or "general",
        "input": input_value,
        "reference_answer": reference_answer,
        "context": _try_json(context) if context is not None else None,
        "expected_behavior": data.get("expected_behavior"),
        "expected_output": _try_json(expected_output) if expected_output is not None else None,
        "expected_tool_calls": _try_json(data.get("expected_tool_calls")),
        "constraints": _try_json(data.get("constraints")) if data.get("constraints") else [],
        "evaluation_method": data.get("evaluation_method"),
        "threshold": data.get("threshold"),
        "severity": (data.get("severity") or "medium"),
        "tags": _try_json(data.get("tags")) if data.get("tags") else [],
        "metadata": metadata,
    }


def _extract_records(content: str, source_format: str) -> list[dict[str, Any]]:
    fmt = source_format.lower()
    if fmt == "json":
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise DatasetImportError(
                [
                    {
                        "record": 0,
                        "field": "content",
                        "message": f"Invalid JSON document: {exc.msg} at line {exc.lineno}.",
                    }
                ]
            ) from exc
        if isinstance(payload, dict):
            for key in ("test_cases", "cases", "data", "records"):
                if isinstance(payload.get(key), list):
                    payload = payload[key]
                    break
            else:
                payload = [payload]
        if not isinstance(payload, list):
            raise DatasetImportError(
                [
                    {
                        "record": 0,
                        "field": "content",
                        "message": (
                            "JSON dataset must be an array of test cases or an object "
                            "with a test_cases array."
                        ),
                    }
                ]
            )
        records: list[dict[str, Any]] = []
        for index, item in enumerate(payload):
            if not isinstance(item, dict):
                raise DatasetImportError(
                    [
                        {
                            "record": index + 1,
                            "field": "record",
                            "message": "Each test case must be a JSON object.",
                        }
                    ]
                )
            records.append(item)
        return records
    if fmt == "jsonl":
        records = []
        for line_number, line in enumerate(content.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise DatasetImportError(
                    [
                        {
                            "record": line_number,
                            "field": "content",
                            "message": f"Invalid JSON on line {line_number}: {exc.msg}.",
                        }
                    ]
                ) from exc
            if not isinstance(item, dict):
                raise DatasetImportError(
                    [
                        {
                            "record": line_number,
                            "field": "record",
                            "message": "Each JSONL line must contain a JSON object.",
                        }
                    ]
                )
            records.append(item)
        return records
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(content))
        if reader.fieldnames is None:
            raise DatasetImportError(
                [{"record": 1, "field": "header", "message": "CSV file has no header row."}]
            )
        normalized_headers = [name.strip() for name in reader.fieldnames]
        unknown = [name for name in normalized_headers if name not in _CSV_FIELDS]
        if unknown:
            raise DatasetImportError(
                [
                    {
                        "record": 1,
                        "field": name,
                        "message": f"Unsupported CSV column {name!r}.",
                    }
                    for name in unknown[:MAX_VALIDATION_ERRORS]
                ]
            )
        records = []
        for row in reader:
            cleaned = {
                (key.strip() if key else key): value
                for key, value in row.items()
                if key is not None and value is not None and value.strip() != ""
            }
            records.append(cleaned)
        return records
    if fmt == "promptfoo":
        from modelbench.datasets.promptfoo import parse_promptfoo_suite

        return parse_promptfoo_suite(content)
    raise DatasetImportError(
        [{"record": 0, "field": "format", "message": f"Unsupported format {source_format!r}."}]
    )


def validate_import_content(content: str, source_format: str) -> list[ParsedTestCase]:
    """Parse and validate every test case, returning all actionable errors."""

    raw_records = _extract_records(content, source_format)
    if not raw_records:
        raise DatasetImportError(
            [
                {
                    "record": 0,
                    "field": "content",
                    "message": "Dataset must contain at least one test case.",
                }
            ]
        )
    errors: list[dict[str, Any]] = []
    cases: list[ParsedTestCase] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_records, start=1):
        normalized = _normalise_record(raw)
        try:
            case_input = TestCaseInput.model_validate(normalized)
        except ValidationError as exc:
            for issue in exc.errors():
                errors.append(
                    {
                        "record": index,
                        "field": ".".join(str(part) for part in issue["loc"]) or "record",
                        "message": issue["msg"],
                    }
                )
            continue
        test_id = (case_input.test_id or f"tc_{index:04d}").strip()
        if not test_id:
            errors.append(
                {"record": index, "field": "test_id", "message": "Test ID must not be blank."}
            )
            continue
        if test_id in seen_ids:
            errors.append(
                {
                    "record": index,
                    "field": "test_id",
                    "message": f"Duplicate test ID {test_id!r}.",
                }
            )
            continue
        if case_input.input in (None, "", {}, []):
            errors.append(
                {"record": index, "field": "input", "message": "Input prompt is required."}
            )
            continue
        seen_ids.add(test_id)
        cases.append(
            ParsedTestCase(
                test_id=test_id,
                category=case_input.category,
                input=case_input.input,
                reference_answer=case_input.reference_answer,
                context=case_input.context,
                expected_behavior=case_input.expected_behavior,
                expected_output=case_input.expected_output,
                expected_tool_calls=case_input.expected_tool_calls,
                constraints=case_input.constraints,
                evaluation_method=case_input.evaluation_method,
                threshold=case_input.threshold,
                severity=case_input.severity,
                tags=case_input.tags,
                metadata=case_input.metadata,
            )
        )
        if len(errors) >= MAX_VALIDATION_ERRORS:
            break
    if errors:
        raise DatasetImportError(errors[:MAX_VALIDATION_ERRORS])
    return cases


def canonical_hash(cases: list[ParsedTestCase]) -> str:
    """Return a stable SHA-256 digest of canonical test case contents."""

    payload = json.dumps(
        [case.as_record() for case in cases],
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def export_jsonl(cases: list[dict[str, Any]]) -> str:
    """Serialize test cases as JSONL."""

    return "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n"


def export_csv(cases: list[dict[str, Any]]) -> str:
    """Serialize test cases as CSV with a stable header."""

    output = io.StringIO()
    fieldnames = [
        "test_id",
        "category",
        "input",
        "expected_output",
        "context",
        "tags",
        "severity",
        "metadata",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for case in cases:
        writer.writerow(
            {
                "test_id": case.get("test_id", ""),
                "category": case.get("category", ""),
                "input": json.dumps(case.get("input"), ensure_ascii=False),
                "expected_output": json.dumps(case.get("expected_output"), ensure_ascii=False),
                "context": json.dumps(case.get("context"), ensure_ascii=False),
                "tags": json.dumps(case.get("tags", []), ensure_ascii=False),
                "severity": case.get("severity", "medium"),
                "metadata": json.dumps(case.get("metadata", {}), ensure_ascii=False),
            }
        )
    return output.getvalue()
