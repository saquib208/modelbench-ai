"""Integration tests for sessions, transactions and the generic repository."""

from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError

from modelbench.database.connection import Database
from modelbench.database.models import ModelRecord
from modelbench.database.repository import BaseRepository


class _ModelRecordRepository(BaseRepository[ModelRecord]):
    model = ModelRecord


def _model(name: str = "ollama-llama") -> ModelRecord:
    return ModelRecord(
        name=name,
        provider_type="ollama",
        model_name="llama3.2",
        base_url="http://localhost:11434",
    )


async def test_session_commits_and_generates_defaults(database: Database) -> None:
    async with database.session() as session:
        record = await _ModelRecordRepository(session).add(_model())

    assert UUID(record.id)
    assert record.created_at.tzinfo is not None or record.created_at is not None
    assert record.updated_at is not None
    assert record.active is True
    assert record.options == {}

    async with database.session() as session:
        loaded = await _ModelRecordRepository(session).get(record.id)
    assert loaded is not None
    assert loaded.name == "ollama-llama"
    assert loaded.provider_type == "ollama"


async def _add_then_fail(database: Database) -> None:
    async with database.session() as session:
        await _ModelRecordRepository(session).add(_model())
        raise RuntimeError("boom")


async def test_session_rolls_back_on_error(database: Database) -> None:
    with pytest.raises(RuntimeError, match="boom"):
        await _add_then_fail(database)

    async with database.session() as session:
        assert await _ModelRecordRepository(session).count() == 0


async def test_repository_crud_and_pagination(database: Database) -> None:
    async with database.session() as session:
        repository = _ModelRecordRepository(session)
        first = await repository.add(_model("first"))
        second = await repository.add(_model("second"))
        assert await repository.count() == 2

        page = await repository.list(limit=1, offset=1)
        assert len(page) == 1
        assert page[0].id in {first.id, second.id}

        await repository.delete(first)
        assert await repository.get(first.id) is None
        assert await repository.count() == 1


async def _add_duplicate(database: Database) -> None:
    async with database.session() as session:
        repository = _ModelRecordRepository(session)
        await repository.add(_model("duplicate"))
        await repository.add(_model("duplicate"))


async def test_unique_model_name_violation_is_raised(database: Database) -> None:
    with pytest.raises(IntegrityError):
        await _add_duplicate(database)


async def test_ping_reports_connectivity(database: Database) -> None:
    await database.ping()
