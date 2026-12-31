"""Async SQLAlchemy engine, session factory and connectivity helpers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from modelbench.database.base import Base


def _engine_kwargs(database_url: str) -> dict[str, Any]:
    if database_url.startswith("sqlite"):
        kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in database_url or database_url.rstrip("/").endswith("sqlite:"):
            kwargs["poolclass"] = StaticPool
        return kwargs
    return {"pool_pre_ping": True, "pool_size": 5, "max_overflow": 10}


class Database:
    """Owns the SQLAlchemy async engine and unit-of-work sessions.

    Production uses PostgreSQL via ``asyncpg``. The class also accepts SQLite
    URLs so integration tests can exercise the same repositories and Alembic
    migrations without an external database server.
    """

    def __init__(self, database_url: str, *, echo: bool = False) -> None:
        self.database_url = database_url
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            echo=echo,
            **_engine_kwargs(database_url),
        )
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
        )

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield a session, committing on success and rolling back on error."""

        session = self.session_factory()
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise
        finally:
            await session.close()

    async def ping(self) -> None:
        """Check that the database accepts a simple query."""

        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def check_schema(self) -> None:
        """Confirm connectivity and that migrations have been applied."""

        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            try:
                await connection.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
                return
            except Exception:
                # Fallback for test/bootstrap environments that use metadata.create_all()
                # without Alembic version tracking.
                await connection.execute(text("SELECT 1 FROM workspace_settings LIMIT 1"))

    async def create_all(self) -> None:
        """Create all tables from ORM metadata (tests and local bootstrap)."""

        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def drop_all(self) -> None:
        """Drop all tables from ORM metadata (tests only)."""

        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)

    async def dispose(self) -> None:
        """Release pooled database connections."""

        await self.engine.dispose()
