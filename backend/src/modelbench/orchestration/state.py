"""Graph state and persistence helpers for benchmark orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.database.models import WorkflowEvent, WorkflowRun


@dataclass
class BenchmarkState:
    """State passed between benchmark workflow nodes."""

    experiment_id: str
    generate_report: bool = False
    report_title: str | None = None
    report_id: str | None = None
    workflow_run_id: str | None = None
    status: str = "running"
    error: str | None = None
    summary: dict[str, Any] = field(default_factory=dict)
    outcome: str | None = None
    route: str = "continue"
    nodes: list[str] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def record_event(
    session: AsyncSession,
    run: WorkflowRun,
    *,
    node: str,
    event_type: str = "node.completed",
    payload: dict[str, Any] | None = None,
) -> WorkflowEvent:
    """Append an ordered workflow event, tracking sequence per run."""

    sequence = 1
    if run.state and isinstance(run.state.get("_event_sequence"), int):
        sequence = int(run.state["_event_sequence"]) + 1
    event = WorkflowEvent(
        workflow_run_id=run.id,
        sequence=sequence,
        node=node,
        event_type=event_type,
        payload=payload or {},
    )
    session.add(event)
    state = dict(run.state or {})
    state["_event_sequence"] = sequence
    run.state = state
    return event


async def workflow_to_dict(
    session: AsyncSession,
    run: WorkflowRun,
    *,
    include_events: bool = True,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": run.id,
        "experiment_id": run.experiment_id,
        "workflow_name": run.workflow_name,
        "thread_id": run.thread_id,
        "status": run.status,
        "error": run.error,
        "started_at": _iso(run.started_at),
        "completed_at": _iso(run.completed_at),
    }
    if include_events:
        events = await session.scalars(
            select(WorkflowEvent)
            .where(WorkflowEvent.workflow_run_id == run.id)
            .order_by(WorkflowEvent.sequence.asc())
        )
        data["events"] = [
            {
                "id": event.id,
                "sequence": event.sequence,
                "node": event.node,
                "event_type": event.event_type,
                "payload": event.payload,
                "created_at": _iso(event.created_at),
            }
            for event in events.all()
        ]
        count = await session.scalar(
            select(func.count())
            .select_from(WorkflowEvent)
            .where(WorkflowEvent.workflow_run_id == run.id)
        )
        data["event_count"] = int(count or 0)
    return data
