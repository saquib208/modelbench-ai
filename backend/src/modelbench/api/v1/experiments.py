"""Experiment, execution, evaluation, comparison and reporting API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.api.dependencies import DatabaseDependency, SettingsDependency
from modelbench.benchmarks.comparator import build_comparison
from modelbench.core.auth import require_permission
from modelbench.core.exceptions import AppError
from modelbench.database.models import Experiment, HumanReview
from modelbench.experiments import service
from modelbench.experiments.schemas import (
    ExperimentCreateRequest,
    ExperimentRunRequest,
    ExperimentUpdateRequest,
    HumanReviewCreateManualRequest,
    HumanReviewCreateRequest,
    HumanReviewUpdateRequest,
)
from modelbench.orchestration.benchmark_graph import run_benchmark_workflow
from modelbench.reporting.report_generator import generate_experiment_report

router = APIRouter(
    prefix="/experiments",
    tags=["experiments"],
    dependencies=[Depends(require_permission("experiments:read"))],
)
executions_router = APIRouter(
    prefix="/executions",
    tags=["experiments"],
    dependencies=[Depends(require_permission("experiments:read"))],
)
evaluations_router = APIRouter(
    prefix="/evaluations",
    tags=["experiments"],
    dependencies=[Depends(require_permission("experiments:read"))],
)
comparisons_router = APIRouter(
    prefix="/comparisons",
    tags=["experiments"],
    dependencies=[Depends(require_permission("experiments:read"))],
)
human_reviews_router = APIRouter(
    prefix="/human-reviews",
    tags=["human-review"],
    dependencies=[Depends(require_permission("reviews:read"))],
)
reports_router = APIRouter(
    prefix="/reports",
    tags=["reports"],
    dependencies=[Depends(require_permission("reports:read"))],
)


@router.get("", summary="List experiments")
async def list_experiments(
    database: DatabaseDependency,
    status: str | None = Query(default=None),
    experiment_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_experiments(
            session,
            status=status,
            experiment_type=experiment_type,
            search=search,
            limit=limit,
        )


@router.post(
    "",
    status_code=201,
    summary="Create a benchmark experiment",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def create_experiment(
    payload: ExperimentCreateRequest,
    database: DatabaseDependency,
    settings: SettingsDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_experiment(session, payload, settings)


@router.get("/{identifier}", summary="Get experiment details")
async def get_experiment(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_experiment(session, identifier)


@router.patch(
    "/{identifier}",
    summary="Update experiment metadata",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def update_experiment(
    identifier: str,
    payload: ExperimentUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.update_experiment(session, identifier, payload)


@router.delete(
    "/{identifier}",
    summary="Delete an experiment",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def delete_experiment(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        await service.delete_experiment(session, identifier)
    return {"id": identifier, "deleted": True}


@router.post(
    "/{identifier}/run",
    summary="Run or resume an experiment",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def run_experiment(
    identifier: str,
    database: DatabaseDependency,
    settings: SettingsDependency,
    payload: ExperimentRunRequest | None = None,
) -> dict[str, Any]:
    options = payload or ExperimentRunRequest()
    async with database.session() as session:
        experiment = await service.find_experiment(session, identifier)
        if experiment.status in {"running", "cancelling"}:
            raise AppError(
                "Experiment is already running.",
                code="experiment_already_running",
                status_code=409,
                details={"experiment_id": experiment.id},
            )
        experiment.status = "queued"
        await session.flush()
        resolved_id = experiment.id

    from modelbench.benchmarks.runner import RUNNING_EXPERIMENTS

    if resolved_id in RUNNING_EXPERIMENTS:
        raise AppError(
            "Experiment is already running.",
            code="experiment_already_running",
            status_code=409,
            details={"experiment_id": resolved_id},
        )
    async with database.session() as background_session:
        try:
            workflow = await run_benchmark_workflow(
                background_session,
                resolved_id,
                settings,
                generate_report=options.generate_report,
                report_title=options.report_title,
            )
        except Exception:
            experiment = await service.find_experiment(background_session, resolved_id)
            experiment.status = "failed"
            experiment.error = "Workflow failed unexpectedly."
            await background_session.flush()
            workflow = {"status": "failed", "error": "Workflow failed unexpectedly."}
    async with database.session() as session:
        detail = await service.get_experiment(session, resolved_id)
        report = None
        report_id = workflow.get("report_id")
        if report_id:
            from modelbench.reporting.report_generator import get_report

            report = await get_report(session, report_id)
        return {
            "experiment": detail,
            "status": workflow.get("status", detail.get("status")),
            "outcome": workflow.get("outcome") or (detail.get("summary") or {}).get("outcome"),
            "summary": detail.get("summary") or {},
            "workflow_run": detail.get("workflow_run"),
            "error": workflow.get("error"),
            "report_id": report_id,
            "report": report,
        }


@router.post(
    "/{identifier}/cancel",
    summary="Request experiment cancellation",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def cancel_experiment(identifier: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.cancel_experiment(session, identifier)


@router.get("/{identifier}/executions", summary="List experiment execution results")
async def list_executions(
    identifier: str,
    database: DatabaseDependency,
    status: str | None = Query(default=None),
    target_id: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_executions(
            session,
            identifier,
            status=status,
            target_id=target_id,
            limit=limit,
        )


@router.get("/{identifier}/evaluations", summary="List experiment evaluations")
async def list_experiment_evaluations(
    identifier: str, database: DatabaseDependency
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await service.list_evaluations_for_experiment(session, identifier)


@router.get("/{identifier}/comparison", summary="Compare targets in an experiment")
async def experiment_comparison(
    identifier: str,
    database: DatabaseDependency,
    baseline_id: str | None = Query(default=None),
    experiment_ids: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        experiment = await service.find_experiment(session, identifier)
        ids = (
            [item.strip() for item in experiment_ids.split(",") if item.strip()]
            if experiment_ids
            else []
        )
        if ids:
            identifiers = ids
        elif baseline_id:
            identifiers = [baseline_id, experiment.id]
        elif experiment.baseline_experiment_id:
            identifiers = [experiment.baseline_experiment_id, experiment.id]
        else:
            identifiers = [experiment.id]
        if len(identifiers) < 2:
            # Compare targets side-by-side inside a single experiment.
            return {
                **(await build_single_experiment_comparison(session, experiment)),
            }
        return await build_comparison(session, identifiers)


async def build_single_experiment_comparison(
    session: AsyncSession, experiment: Experiment
) -> dict[str, Any]:
    detail = await service.experiment_to_dict(session, experiment, include_workflow=False)
    summary = dict(detail.get("summary") or {})
    columns = []
    for item in summary.get("by_target") or []:
        columns.append(
            {
                **item,
                "experiment_id": experiment.id,
                "experiment_name": experiment.name,
                "target_key": f"{experiment.id}:{item.get('target_id')}",
                "target_label": item.get("target_label") or item.get("target_id"),
            }
        )
    return {
        "experiments": [detail],
        "columns": columns,
        "matrix": [],
        "leaders": {},
        "warnings": [],
        "controlled": True,
        "baseline_deltas": [],
        "single_experiment": True,
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").UTC).isoformat(),
    }


@router.post(
    "/{identifier}/reports",
    status_code=201,
    summary="Generate a report from an experiment",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def create_experiment_report(
    identifier: str,
    database: DatabaseDependency,
    title: str | None = Query(default=None),
    report_type: str | None = Query(default=None),
) -> dict[str, Any]:
    async with database.session() as session:
        return await generate_experiment_report(
            session,
            identifier,
            title=title,
            report_type=report_type,
        )


@comparisons_router.get("", summary="Compare two or more experiments")
async def compare_experiments(
    database: DatabaseDependency,
    experiment_ids: str = Query(..., description="Comma-separated experiment IDs or codes"),
) -> dict[str, Any]:
    identifiers = [item.strip() for item in experiment_ids.split(",") if item.strip()]
    async with database.session() as session:
        return await build_comparison(session, identifiers)


@executions_router.get("/{execution_id}", summary="Get execution detail")
async def get_execution(execution_id: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_execution(session, execution_id)


@evaluations_router.get("/{evaluation_id}", summary="Get evaluation detail")
async def get_evaluation(evaluation_id: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await service.get_evaluation(session, evaluation_id)


@evaluations_router.post(
    "/{evaluation_id}/review",
    status_code=201,
    summary="Route an evaluation to the human review queue",
    dependencies=[Depends(require_permission("experiments:write"))],
)
async def review_evaluation(
    evaluation_id: str,
    database: DatabaseDependency,
    payload: HumanReviewCreateRequest | None = None,
) -> dict[str, Any]:
    async with database.session() as session:
        return await service.create_human_review_from_evaluation(session, evaluation_id, payload)


@human_reviews_router.get("", summary="List human reviews")
async def list_human_reviews(
    database: DatabaseDependency,
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    search: str | None = Query(default=None),
    experiment_id: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    async with database.session() as session:
        return await list_reviews(
            session,
            status=status,
            priority=priority,
            search=search,
            experiment_id=experiment_id,
        )


@human_reviews_router.post(
    "",
    status_code=201,
    summary="Create a manual human review",
    dependencies=[Depends(require_permission("reviews:write"))],
)
async def create_manual_review(
    payload: HumanReviewCreateManualRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await create_manual_human_review(session, payload)


@human_reviews_router.get("/{review_id}", summary="Get a human review")
async def get_human_review(review_id: str, database: DatabaseDependency) -> dict[str, Any]:
    async with database.session() as session:
        return await get_human_review_detail(session, review_id)


@human_reviews_router.patch(
    "/{review_id}",
    summary="Adjudicate a human review",
    dependencies=[Depends(require_permission("reviews:write"))],
)
async def update_human_review(
    review_id: str,
    payload: HumanReviewUpdateRequest,
    database: DatabaseDependency,
) -> dict[str, Any]:
    async with database.session() as session:
        return await adjudicate_human_review(session, review_id, payload)


@human_reviews_router.get(
    "/export/calibration", summary="Export human-labelled calibration examples"
)
async def export_calibration(database: DatabaseDependency) -> Response:
    async with database.session() as session:
        content = await export_review_calibration_csv(session)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="human-review-calibration.csv"'},
    )


@reports_router.get("", summary="List generated reports")
async def list_reports(
    database: DatabaseDependency,
    report_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    from modelbench.reporting.report_generator import list_reports as service_list_reports

    async with database.session() as session:
        return await service_list_reports(session, report_type=report_type, search=search)


@reports_router.post(
    "",
    status_code=201,
    summary="Generate a portfolio report",
    dependencies=[Depends(require_permission("reports:write"))],
)
async def create_report(
    database: DatabaseDependency,
    report_type: str = Query(default="executive"),
    title: str | None = Query(default=None),
) -> dict[str, Any]:
    from modelbench.reporting.report_generator import generate_portfolio_report

    async with database.session() as session:
        return await generate_portfolio_report(session, report_type=report_type, title=title)


@reports_router.get("/{report_id}", summary="Get report metadata and sections")
async def get_report(report_id: str, database: DatabaseDependency) -> dict[str, Any]:
    from modelbench.reporting.report_generator import get_report as service_get_report

    async with database.session() as session:
        return await service_get_report(session, report_id)


@reports_router.get("/{report_id}/export", summary="Export a report")
async def export_report(
    report_id: str,
    database: DatabaseDependency,
    format: str = Query(default="csv"),
) -> Response:
    from modelbench.reporting.export import export_report as render_report
    from modelbench.reporting.report_generator import get_report as service_get_report

    async with database.session() as session:
        report = await service_get_report(session, report_id)
    try:
        content, media_type, filename = render_report(report, format)
    except ValueError as exc:
        raise AppError(
            str(exc),
            code="unsupported_export_format",
            status_code=422,
            details={"supported": ["csv", "json", "md", "pdf"]},
        ) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@reports_router.delete(
    "/{report_id}",
    summary="Delete a report",
    dependencies=[Depends(require_permission("reports:write"))],
)
async def delete_report(report_id: str, database: DatabaseDependency) -> dict[str, Any]:
    from modelbench.reporting.report_generator import delete_report as service_delete_report

    async with database.session() as session:
        await service_delete_report(session, report_id)
    return {"id": report_id, "deleted": True}


# --- Human review service implementation ---


async def _find_review(session: AsyncSession, identifier: str) -> HumanReview:
    review = await session.get(HumanReview, identifier)
    if review is None:
        by_code = await session.scalars(
            select(HumanReview).where(HumanReview.review_code == identifier)
        )
        review = by_code.first()
    if review is None:
        raise AppError(
            f"Human review {identifier!r} was not found.",
            code="human_review_not_found",
            status_code=404,
        )
    return review


async def _review_detail(session: AsyncSession, review: HumanReview) -> dict[str, Any]:
    data = service.human_review_to_dict(review)
    data["context"] = None
    if review.execution_id:
        try:
            execution = await service.get_execution(session, review.execution_id)
            request = execution.get("request") or {}
            case = execution.get("test_case") or {}
            data["context"] = {
                "messages": request.get("messages"),
                "context": case.get("context"),
                "reference_answer": case.get("reference_answer"),
                "expected_output": case.get("expected_output"),
            }
        except AppError:
            data["context"] = None
    data["history"] = [
        {
            "action": "review.created",
            "detail": review.disagreement_note or "Routed for human adjudication.",
            "created_at": data.get("created_at"),
        }
    ]
    if review.decision:
        data["history"].append(
            {
                "action": "review.resolved",
                "detail": review.comment or f"Decision: {review.decision}",
                "created_at": data.get("updated_at"),
            }
        )
    return data


async def list_reviews(
    session: AsyncSession,
    *,
    status: str | None = None,
    priority: str | None = None,
    search: str | None = None,
    experiment_id: str | None = None,
) -> list[dict[str, Any]]:
    rows = list(
        (await session.scalars(select(HumanReview).order_by(HumanReview.created_at.desc()))).all()
    )
    query = search.strip().lower() if search else None
    items: list[dict[str, Any]] = []
    for review in rows:
        if (
            status
            and status.lower() not in {"all", "all statuses"}
            and review.status.lower() != status.lower()
        ):
            continue
        if (
            priority
            and priority.lower() not in {"all", "all priorities"}
            and review.priority.lower() != priority.lower()
        ):
            continue
        if experiment_id and review.experiment_id != experiment_id:
            continue
        if query:
            haystack = " ".join(
                [
                    review.review_code,
                    review.model_label,
                    review.evaluator_name,
                    review.case_label,
                    review.test_case_label,
                    review.reviewer,
                ]
            ).lower()
            if query not in haystack:
                continue
        items.append(await _review_detail(session, review))
    return items


async def get_human_review_detail(session: AsyncSession, identifier: str) -> dict[str, Any]:
    review = await _find_review(session, identifier)
    return await _review_detail(session, review)


async def create_manual_human_review(
    session: AsyncSession,
    payload: HumanReviewCreateManualRequest,
) -> dict[str, Any]:
    review = HumanReview(
        review_code=service._review_code(),
        case_label=payload.case_label,
        test_case_label=payload.case_label,
        model_label=payload.model_label,
        evaluator_key=payload.evaluator_key,
        evaluator_name=payload.evaluator_key.replace("_", " ").title(),
        ai_score=payload.ai_score,
        priority=payload.priority,
        status="pending",
        prompt=payload.prompt,
        expected_answer=payload.expected_answer,
        model_output=payload.model_output,
        judge_rationale=payload.judge_rationale,
        disagreement_note=payload.disagreement_note,
    )
    session.add(review)
    await session.flush()
    from modelbench.core.audit import record_audit

    record_audit(
        session,
        action="human_review.created",
        detail=f"Manual human review {review.review_code} created.",
        target_type="human_review",
        target_id=review.id,
    )
    return await _review_detail(session, review)


async def adjudicate_human_review(
    session: AsyncSession,
    identifier: str,
    payload: HumanReviewUpdateRequest,
) -> dict[str, Any]:
    review = await _find_review(session, identifier)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("decision") is not None:
        review.decision = changes["decision"]
        review.status = "escalated" if review.decision == "escalate" else "resolved"
    if changes.get("status") is not None:
        review.status = changes["status"]
    if changes.get("final_score") is not None:
        review.final_score = float(changes["final_score"])
    if changes.get("comment") is not None:
        review.comment = changes["comment"]
    if changes.get("reviewer") is not None:
        review.reviewer = changes["reviewer"]
    if changes.get("priority") is not None:
        review.priority = changes["priority"]
    await session.flush()
    from modelbench.core.audit import record_audit

    record_audit(
        session,
        action="human_review.updated",
        detail=f"Human review {review.review_code} updated ({review.status}).",
        target_type="human_review",
        target_id=review.id,
        metadata={"decision": review.decision, "final_score": review.final_score},
    )
    return await _review_detail(session, review)


async def export_review_calibration_csv(session: AsyncSession) -> str:
    import csv
    import io

    rows = list(
        (
            await session.scalars(
                select(HumanReview)
                .where(HumanReview.status == "resolved")
                .order_by(HumanReview.created_at.asc())
            )
        ).all()
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "review_code",
            "case_label",
            "model_label",
            "evaluator_key",
            "ai_score",
            "final_score",
            "decision",
            "comment",
            "reviewer",
            "created_at",
            "updated_at",
        ]
    )
    for review in rows:
        writer.writerow(
            [
                review.review_code,
                review.case_label,
                review.model_label,
                review.evaluator_key,
                review.ai_score,
                review.final_score,
                review.decision,
                review.comment,
                review.reviewer,
                review.created_at.isoformat() if review.created_at else "",
                review.updated_at.isoformat() if review.updated_at else "",
            ]
        )
    return buffer.getvalue()
