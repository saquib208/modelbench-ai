from __future__ import annotations

from modelbench.analytics.service import performance_analytics
from modelbench.database.connection import Database
from modelbench.database.models.executions import Experiment


async def test_performance_filter_experiment_options_are_unique(database: Database) -> None:
    async with database.session() as session:
        session.add_all(
            [
                Experiment(name="New Benchmark Run", code="exp_a"),
                Experiment(name="New Benchmark Run", code="exp_b"),
            ]
        )
        await session.commit()

        result = await performance_analytics(session)

    options = result["filters"]["options"]
    assert options["experiments"] == ["New Benchmark Run"]
