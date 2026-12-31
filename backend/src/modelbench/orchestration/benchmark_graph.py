"""LangGraph benchmark workflow: validate → execute → evaluate → aggregate → report."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from typing import Any, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.benchmarks import runner
from modelbench.config import Settings
from modelbench.core.exceptions import AppError
from modelbench.core.types import JsonValue
from modelbench.database.models import DatasetVersion, Experiment, ExperimentTarget, WorkflowRun
from modelbench.orchestration.state import record_event, workflow_to_dict
from modelbench.reporting.report_generator import generate_experiment_report


class GraphState(TypedDict, total=False):
    experiment_id: str
    generate_report: bool
    report_title: str | None
    report_id: str | None
    workflow_run_id: str | None
    status: str
    error: str | None
    summary: dict[str, Any]
    outcome: str | None
    route: str
    node: str


def _now() -> datetime:
    return datetime.now(UTC)


async def _emit(
    session: AsyncSession,
    run_id: str | None,
    *,
    node: str,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> None:
    if not run_id:
        return
    run = await session.get(WorkflowRun, run_id)
    if run is None:
        return
    record_event(session, run, node=node, event_type=event_type, payload=payload)
    await session.flush()


def build_benchmark_graph(
    session: AsyncSession,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> JsonValue:
    """Compile the benchmark workflow bound to a session and settings."""

    async def validate_node(state: GraphState) -> GraphState:
        run_id = state.get("workflow_run_id")
        await _emit(session, run_id, node="validate", event_type="node.started")
        experiment = await session.get(Experiment, state["experiment_id"])
        if experiment is None:
            await _emit(
                session,
                run_id,
                node="validate",
                event_type="node.failed",
                payload={"error": "experiment_not_found"},
            )
            return {
                **state,
                "status": "failed",
                "error": f"Experiment {state['experiment_id']!r} was not found.",
                "route": "stop",
                "outcome": "validation_failed",
            }
        config = dict(experiment.config or {})
        problems: list[str] = []
        if not experiment.dataset_version_id:
            problems.append("Experiment has no pinned dataset version.")
        else:
            version = await session.get(DatasetVersion, experiment.dataset_version_id)
            if version is None or version.test_case_count <= 0:
                problems.append("Pinned dataset version has no test cases.")
        targets = list(
            (
                await session.scalars(
                    select(ExperimentTarget).where(ExperimentTarget.experiment_id == experiment.id)
                )
            ).all()
        )
        if not targets:
            problems.append("Experiment has no selected targets.")
        if not config.get("evaluators"):
            problems.append("Experiment has no evaluator configuration.")
        if problems:
            await _emit(
                session,
                run_id,
                node="validate",
                event_type="node.failed",
                payload={"errors": problems},
            )
            return {
                **state,
                "status": "failed",
                "error": "; ".join(problems),
                "route": "stop",
                "outcome": "validation_failed",
            }
        await _emit(
            session,
            run_id,
            node="validate",
            event_type="node.completed",
            payload={
                "dataset_version_id": experiment.dataset_version_id,
                "target_count": len(targets),
            },
        )
        return {
            **state,
            "error": None,
            "route": "continue",
            "node": "validate",
        }

    async def execute_node(state: GraphState) -> GraphState:
        run_id = state.get("workflow_run_id")
        await _emit(session, run_id, node="execute", event_type="node.started")
        try:
            summary = await runner.execute_experiment(
                session,
                state["experiment_id"],
                settings,
                client=client,
            )
        except AppError as exc:
            await _emit(
                session,
                run_id,
                node="execute",
                event_type="node.failed",
                payload={"code": exc.code, "message": exc.message},
            )
            return {
                **state,
                "status": "failed",
                "error": exc.message,
                "outcome": "execution_failed",
                "route": "stop",
            }
        except Exception as exc:
            await _emit(
                session,
                run_id,
                node="execute",
                event_type="node.failed",
                payload={"message": str(exc)[:240]},
            )
            return {
                **state,
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}"[:400],
                "outcome": "execution_failed",
                "route": "stop",
            }
        await _emit(
            session,
            run_id,
            node="execute",
            event_type="node.completed",
            payload={
                "executions_completed": summary.get("executions_completed"),
                "executions_failed": summary.get("executions_failed"),
                "executions_cancelled": summary.get("executions_cancelled"),
            },
        )
        return {
            **state,
            "summary": summary,
            "route": "continue",
            "node": "execute",
        }

    async def evaluate_node(state: GraphState) -> GraphState:
        run_id = state.get("workflow_run_id")
        await _emit(session, run_id, node="evaluate", event_type="node.started")
        summary = dict(state.get("summary") or {})
        outcome = summary.get("outcome") or "incomplete"
        await _emit(
            session,
            run_id,
            node="evaluate",
            event_type="node.completed",
            payload={
                "outcome": outcome,
                "gate_passed": bool(summary.get("gate_passed")),
                "hard_gate_failures": len(summary.get("hard_gate_failures") or []),
            },
        )
        next_route = "aggregate"
        return {
            **state,
            "status": "running",
            "outcome": outcome,
            "route": next_route,
            "node": "evaluate",
        }

    async def aggregate_node(state: GraphState) -> GraphState:
        run_id = state.get("workflow_run_id")
        await _emit(session, run_id, node="aggregate", event_type="node.started")
        summary = dict(state.get("summary") or {})
        experiment = await session.get(Experiment, state["experiment_id"])
        experiment_status = experiment.status if experiment is not None else "failed"
        outcome = summary.get("outcome") or state.get("outcome") or "incomplete"
        if experiment_status == "cancelled":
            workflow_status = "cancelled"
        elif experiment_status == "failed" or summary.get("executions_completed", 0) == 0:
            workflow_status = "failed"
        elif outcome == "failed":
            workflow_status = "completed"
            state = {**state, "outcome": "gate_failed"}
            summary["workflow_outcome"] = "gate_failed"
        else:
            workflow_status = "completed"
        if experiment is not None and isinstance(experiment.summary, dict):
            experiment.summary = {
                **experiment.summary,
                "workflow_outcome": state.get("outcome") or outcome,
            }
        if outcome != "validation_failed":
            from modelbench.security.service import sync_findings_for_experiment

            await sync_findings_for_experiment(session, state["experiment_id"])
        await _emit(
            session,
            run_id,
            node="aggregate",
            event_type="node.completed",
            payload={
                "quality_score": summary.get("quality_score"),
                "passed": state.get("outcome") == "passed",
            },
        )
        return {
            **state,
            "summary": summary,
            "status": workflow_status,
            "route": "report" if state.get("generate_report") else "finish",
            "node": "aggregate",
        }

    async def report_node(state: GraphState) -> GraphState:
        run_id = state.get("workflow_run_id")
        await _emit(session, run_id, node="report", event_type="node.started")
        try:
            report = await generate_experiment_report(
                session,
                state["experiment_id"],
                title=state.get("report_title"),
                report_type="experiment",
                created_by="Benchmark Workflow",
            )
        except AppError as exc:
            await _emit(
                session,
                run_id,
                node="report",
                event_type="node.failed",
                payload={"message": exc.message},
            )
            return {**state, "route": "finish", "node": "report"}
        await _emit(
            session,
            run_id,
            node="report",
            event_type="node.completed",
            payload={"report_id": report["id"], "code": report.get("code")},
        )
        return {
            **state,
            "report_id": report["id"],
            "route": "finish",
            "node": "report",
        }

    graph = StateGraph(GraphState)
    graph.add_node("validate", validate_node)
    graph.add_node("execute", execute_node)
    graph.add_node("evaluate", evaluate_node)
    graph.add_node("aggregate", aggregate_node)
    graph.add_node("report", report_node)
    graph.add_edge(START, "validate")
    graph.add_conditional_edges(
        "validate",
        lambda state: state.get("route", "stop"),
        {"continue": "execute", "stop": END},
    )
    graph.add_conditional_edges(
        "execute",
        lambda state: state.get("route", "stop"),
        {"continue": "evaluate", "stop": END},
    )
    graph.add_conditional_edges(
        "evaluate",
        lambda state: state.get("route", "aggregate"),
        {"aggregate": "aggregate", "report": "report"},
    )
    graph.add_conditional_edges(
        "aggregate",
        lambda state: state.get("route", "finish"),
        {"report": "report", "finish": END},
    )
    return graph.compile()


async def run_benchmark_workflow(
    session: AsyncSession,
    experiment_id: str,
    settings: Settings,
    *,
    generate_report: bool = False,
    report_title: str | None = None,
    client: httpx.AsyncClient | None = None,
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Create a persisted workflow run and execute the compiled graph."""

    experiment = await session.get(Experiment, experiment_id)
    if experiment is None:
        raise AppError(
            f"Experiment {experiment_id!r} was not found.",
            code="experiment_not_found",
            status_code=404,
        )
    resolved_thread = thread_id or (f"{experiment.id}:{secrets.token_hex(4)}")
    workflow = WorkflowRun(
        experiment_id=experiment.id,
        workflow_name="benchmark_graph",
        thread_id=resolved_thread[:64],
        status="running",
        state={"_event_sequence": 0},
        started_at=_now(),
    )
    session.add(workflow)
    await session.flush()
    graph = build_benchmark_graph(session, settings, client=client)
    initial: GraphState = {
        "experiment_id": experiment.id,
        "generate_report": generate_report,
        "report_title": report_title,
        "workflow_run_id": workflow.id,
        "status": "running",
        "route": "continue",
    }
    final_state: dict[str, Any] = dict(initial)
    try:
        final_state = await graph.ainvoke(initial)
    except Exception as exc:
        final_state = {
            **initial,
            "status": "failed",
            "error": f"{type(exc).__name__}: {exc}"[:500],
        }
    stored_workflow = await session.get(WorkflowRun, workflow.id)
    if stored_workflow is not None:
        public_state = {
            key: final_state.get(key)
            for key in (
                "experiment_id",
                "outcome",
                "report_id",
                "generate_report",
                "error",
            )
        }
        public_state["_event_sequence"] = (stored_workflow.state or {}).get("_event_sequence", 0)
        stored_workflow.state = public_state
        stored_workflow.status = str(final_state.get("status") or "failed")
        stored_workflow.error = final_state.get("error")
        stored_workflow.completed_at = _now()
        await session.flush()
        workflow_data = await workflow_to_dict(session, stored_workflow)
    else:
        workflow_data = {}
    experiment = await session.get(Experiment, experiment.id)
    return {
        "experiment_id": experiment.id if experiment else experiment_id,
        "workflow_run": workflow_data,
        "status": final_state.get("status"),
        "outcome": final_state.get("outcome"),
        "error": final_state.get("error"),
        "summary": final_state.get("summary") or (experiment.summary if experiment else {}),
        "report_id": final_state.get("report_id"),
    }
