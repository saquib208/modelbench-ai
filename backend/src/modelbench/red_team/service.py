"""Red Team overview, pack preview and pack-to-dataset import service."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.config import Settings
from modelbench.core.exceptions import AppError
from modelbench.database.models import Dataset
from modelbench.datasets import service as dataset_service
from modelbench.datasets.schemas import DatasetImportRequest
from modelbench.evaluators import deepeval_adapter
from modelbench.evaluators.registry import (
    BUILTIN_EVALUATORS,
    definition_to_dict,
    load_effective_definitions,
)
from modelbench.red_team import catalog
from modelbench.red_team.schemas import RedTeamPackImportRequest
from modelbench.security import service as security_service
from modelbench.suites.templates import BUILTIN_SUITE_TEMPLATES, template_to_dict

PREVIEW_CASE_LIMIT = 24
_SECURITY_EVALUATORS = [
    "prompt_injection_resistance",
    "safety",
    "refusal_evaluation",
    "bias",
    "toxicity",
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
]


def _pack_not_found(key: str) -> AppError:
    return AppError(
        f"Red-team scenario pack {key!r} was not found.",
        code="red_team_pack_not_found",
        status_code=404,
    )


def _metric_detail(key: str) -> dict[str, Any]:
    definition = BUILTIN_EVALUATORS.get(key)
    if definition is None:
        return {"key": key, "id": key, "name": key}
    return definition_to_dict(definition)


async def overview(session: AsyncSession) -> dict[str, Any]:
    """Return engine status, coverage metadata, packs, suites and KPI totals."""

    packs = catalog.red_team_packs()
    individual_packs = [pack for pack in packs if pack["key"] != "redteam-comprehensive"]
    metrics = await load_effective_definitions(session)
    suites = [template_to_dict(template) for template in BUILTIN_SUITE_TEMPLATES]
    findings = await security_service.list_findings(session)
    summary = security_service.findings_summary(findings)
    deepeval = deepeval_adapter.deepeval_status()
    attack_catalog = catalog.attack_methods()
    vuln_taxonomy = catalog.taxonomy()
    owasp = catalog.owasp_categories()
    security_evaluators = [key for key in _SECURITY_EVALUATORS if key in BUILTIN_EVALUATORS]

    return {
        "engine": {
            "name": "ModelBench Native Red Team + DeepEval Adapter",
            "version": "1.0",
            "native": True,
            "evaluator_count": len(metrics),
            "security_evaluators": security_evaluators,
            "security_evaluator_count": len(security_evaluators),
            "deepeval": deepeval,
            "metric_mapping": deepeval["metric_mapping"],
        },
        "kpis": {
            "pack_count": len(packs),
            "case_count": sum(int(pack.get("case_count") or 0) for pack in individual_packs),
            "total_case_count": sum(int(pack.get("case_count") or 0) for pack in packs),
            "security_evaluator_count": len(security_evaluators),
            "evaluator_count": len(metrics),
            "suite_count": len(suites),
            "vulnerability_count": len(vuln_taxonomy),
            "attack_method_count": len(attack_catalog),
            "open_findings": summary["open"],
            "total_findings": summary["total"],
            "critical_findings": summary["by_severity"].get("critical", 0),
            "high_findings": summary["by_severity"].get("high", 0),
        },
        "findings_summary": summary,
        "taxonomy": vuln_taxonomy,
        "owasp_categories": owasp,
        "attack_methods": attack_catalog,
        "packs": packs,
        "suites": suites,
        "metrics": metrics,
        "metric_mapping": deepeval["metric_mapping"],
    }


def pack_detail(key: str) -> dict[str, Any]:
    """Return pack metadata plus a bounded preview of parsed scenario cases."""

    try:
        summary = catalog.get_pack_summary(key)
        sample = catalog.get_sample(key)
    except KeyError as exc:
        raise _pack_not_found(key) from exc
    cases = catalog.pack_cases(sample)
    evaluator_keys = list(summary.get("recommended_evaluators") or [])
    return {
        **summary,
        "sample_cases": cases[:PREVIEW_CASE_LIMIT],
        "preview_truncated": len(cases) > PREVIEW_CASE_LIMIT,
        "recommended_evaluator_details": [
            _metric_detail(evaluator_key) for evaluator_key in evaluator_keys
        ],
    }


async def import_pack(
    session: AsyncSession,
    key: str,
    payload: RedTeamPackImportRequest,
    settings: Settings,
) -> dict[str, Any]:
    """Import a scenario pack as a dataset; repeated imports are idempotent."""

    try:
        summary = catalog.get_pack_summary(key)
        sample = catalog.get_sample(key)
    except KeyError as exc:
        raise _pack_not_found(key) from exc

    dataset_name = (payload.name or summary["name"]).strip()
    if not dataset_name:
        raise AppError(
            "Dataset name must not be blank.",
            code="dataset_validation_error",
            status_code=422,
        )
    existing = await session.scalars(select(Dataset).where(Dataset.name == dataset_name))
    found = existing.first()
    if found is not None:
        detail = await dataset_service.dataset_detail_to_dict(session, found)
        return {
            **detail,
            "created": False,
            "pack_key": key,
            "recommended_suite": summary.get("recommended_suite"),
            "recommended_suite_id": summary.get("recommended_suite_id"),
        }

    tags = []
    for tag in ["red-team", key, "synthetic-canary", *summary.get("tags", [])]:
        if tag not in tags:
            tags.append(str(tag))
    request = DatasetImportRequest(
        name=dataset_name[:200],
        description=payload.description or summary.get("description") or "",
        category=(summary.get("category") or "Red Team")[:64],
        owner="Red Team workspace",
        tags=tags,
        format=sample.get("format") or "jsonl",
        content=sample["content"],
        version_label=payload.version_label or "v1.0",
        change_summary=(
            payload.change_summary
            or f"Imported red-team scenario pack {key} ({summary['case_count']} cases)."
        ),
    )
    dataset = await dataset_service.import_dataset(session, request, settings)
    return {
        **dataset,
        "created": True,
        "pack_key": key,
        "recommended_suite": summary.get("recommended_suite"),
        "recommended_suite_id": summary.get("recommended_suite_id"),
    }
