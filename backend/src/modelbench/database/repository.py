"""Generic repository base for SQLAlchemy-backed domain repositories."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modelbench.database.base import Base


class BaseRepository[ModelT: Base]:
    """Provide basic persistence operations for one ORM model.

    Repositories never commit: they flush changes inside the caller's unit of
    work so services can compose multiple repository calls atomically.
    """

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, entity: ModelT) -> ModelT:
        """Add an entity and flush it so generated values are available."""

        self.session.add(entity)
        await self.session.flush()
        return entity

    async def get(self, entity_id: str) -> ModelT | None:
        """Return an entity by primary key or ``None`` if it does not exist."""

        return await self.session.get(self.model, entity_id)

    async def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        """Return a bounded page of entities."""

        statement = select(self.model).limit(limit).offset(offset)
        result = await self.session.scalars(statement)
        return list(result.all())

    async def count(self) -> int:
        """Return the number of stored entities."""

        result = await self.session.scalar(select(func.count()).select_from(self.model))
        return int(result or 0)

    async def delete(self, entity: ModelT) -> None:
        """Delete an entity and flush the change."""

        await self.session.delete(entity)
        await self.session.flush()
