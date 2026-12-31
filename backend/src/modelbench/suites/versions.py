"""Immutable suite version snapshots and helpers."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from typing import Any

from modelbench.database.models import TestSuite, TestSuiteVersion


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def content_hash(snapshot: dict[str, Any]) -> str:
    """Return a stable hash of the scoring-relevant suite configuration."""

    material = {
        "name": snapshot.get("name", ""),
        "description": snapshot.get("description", ""),
        "category": snapshot.get("category", ""),
        "dataset_version_id": snapshot.get("dataset_version_id"),
        "evaluators": snapshot.get("evaluators") or [],
        "hard_gates": snapshot.get("hard_gates") or [],
        "pass_threshold": snapshot.get("pass_threshold"),
    }
    encoded = json.dumps(material, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def next_version_label(label: str, revision: int) -> str:
    """Bump ``v1.0`` to ``v1.1`` or append a revision suffix for free-form labels."""

    cleaned = (label or "v1.0").strip()
    match = re.match(r"^(.*?)(\d+)\.(\d+)$", cleaned)
    if match:
        return f"{match.group(1)}{match.group(2)}.{int(match.group(3)) + 1}"
    match = re.match(r"^(.*?)(\d+)$", cleaned)
    if match:
        return f"{match.group(1)}{int(match.group(2)) + 1}"
    return f"{cleaned}-r{revision}"


def suite_snapshot(suite: TestSuite) -> dict[str, Any]:
    """Build a frozen configuration snapshot from a persisted suite."""

    snapshot = {
        "name": suite.name,
        "description": suite.description,
        "category": suite.category,
        "dataset_version_id": suite.dataset_version_id,
        "evaluators": [dict(item) for item in (suite.evaluators or [])],
        "hard_gates": [dict(item) for item in (suite.hard_gates or [])],
        "pass_threshold": suite.pass_threshold,
        "case_count": suite.case_count,
    }
    return snapshot


def make_suite_version(
    suite: TestSuite,
    *,
    revision: int,
    version_label: str,
) -> TestSuiteVersion:
    snapshot = suite_snapshot(suite)
    return TestSuiteVersion(
        suite_id=suite.id,
        revision=revision,
        version_label=version_label,
        name=suite.name,
        description=suite.description,
        category=suite.category,
        dataset_version_id=suite.dataset_version_id,
        evaluators=snapshot["evaluators"],
        hard_gates=snapshot["hard_gates"],
        pass_threshold=suite.pass_threshold,
        case_count=suite.case_count,
        content_hash=content_hash(snapshot),
    )


def suite_version_to_dict(row: TestSuiteVersion, *, current: bool) -> dict[str, Any]:
    return {
        "id": row.id,
        "suite_id": row.suite_id,
        "revision": row.revision,
        "version_label": row.version_label,
        "name": row.name,
        "description": row.description,
        "category": row.category,
        "dataset_version_id": row.dataset_version_id,
        "evaluators": [dict(item) for item in (row.evaluators or [])],
        "hard_gates": [dict(item) for item in (row.hard_gates or [])],
        "pass_threshold": row.pass_threshold,
        "case_count": row.case_count,
        "content_hash": row.content_hash,
        "immutable": True,
        "current": current,
        "created_at": iso(row.created_at),
    }


def template_version_snapshot(template: dict[str, Any]) -> dict[str, Any]:
    """Return the immutable snapshot for a built-in template release."""

    snapshot = {
        "name": template["name"],
        "description": template["description"],
        "category": template["category"],
        "dataset_version_id": None,
        "evaluators": [dict(item) for item in template["evaluators"]],
        "hard_gates": [dict(item) for item in template["hard_gates"]],
        "pass_threshold": template["pass_threshold"],
        "case_count": template.get("case_count", 0),
    }
    return {
        "id": f"{template['id']}@{template['version_label']}",
        "suite_id": template["id"],
        "revision": 1,
        "version_label": template["version_label"],
        "name": template["name"],
        "description": template["description"],
        "category": template["category"],
        "dataset_version_id": None,
        "evaluators": snapshot["evaluators"],
        "hard_gates": snapshot["hard_gates"],
        "pass_threshold": template["pass_threshold"],
        "case_count": template.get("case_count", 0),
        "content_hash": content_hash(snapshot),
        "immutable": True,
        "current": True,
        "created_at": None,
    }


def template_version_history(template: dict[str, Any]) -> list[dict[str, Any]]:
    """Return superseded template releases followed by the current release."""

    items: list[dict[str, Any]] = []
    previous = template.get("previous_versions") or []
    for index, older in enumerate(previous, start=1):
        merged = {**template, **older}
        snapshot = template_version_snapshot(merged)
        snapshot["id"] = f"{template['id']}@{merged['version_label']}"
        snapshot["revision"] = index
        snapshot["current"] = False
        items.append(snapshot)
    current = template_version_snapshot(template)
    current["revision"] = len(items) + 1
    items.append(current)
    return items
