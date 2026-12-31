"""Simple polling worker for queued benchmark experiments."""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from modelbench.config import Settings, get_settings
from modelbench.database.connection import Database
from modelbench.database.models import Experiment
from modelbench.orchestration.benchmark_graph import run_benchmark_workflow

logger = logging.getLogger(__name__)


async def run_once(database: Database, settings: Settings) -> str | None:
    """Claim one queued experiment and run it."""
    async with database.session() as session:
        result = await session.scalars(
            select(Experiment)
            .where(Experiment.status == "queued")
            .order_by(Experiment.created_at.asc())
        )
        experiment = result.first()
        if experiment is None:
            return None
        experiment.status = "running"
        experiment_id = experiment.id
        await session.flush()

    async with database.session() as session:
        await run_benchmark_workflow(session, experiment_id, settings, generate_report=True)
    return experiment_id


async def run_forever(poll_seconds: float = 2.0) -> None:
    settings = get_settings()
    db = Database(settings.database_url)
    try:
        while True:
            processed = await run_once(db, settings)
            if processed:
                logger.info("Processed queued experiment %s", processed)
            else:
                await asyncio.sleep(poll_seconds)
    finally:
        await db.dispose()


if __name__ == "__main__":
    asyncio.run(run_forever())
