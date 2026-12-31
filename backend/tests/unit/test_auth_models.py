import pytest
from pydantic import ValidationError
from sqlalchemy import select

from modelbench.database.models import User, UserSession
from modelbench.workspace.schemas import ApiKeyCreateRequest


async def test_user_defaults_and_session_cascade(database):
    async with database.session() as session:
        user = User(
            email="alice@example.com",
            name="Alice",
            password_hash="hash",
        )
        session.add(user)
        await session.flush()
        assert user.role == "viewer"
        assert user.is_active is True
        session_row = UserSession(
            user_id=user.id,
            token_hash="a" * 64,
            expires_at=user.created_at,
            absolute_expires_at=user.created_at,
            last_seen_at=user.created_at,
        )
        session.add(session_row)
        await session.flush()
        assert (await session.scalars(select(UserSession))).all()

    async with database.session() as session:
        stored = await session.get(User, user.id)
        assert stored is not None
        await session.delete(stored)
        await session.flush()
        remaining = (await session.scalars(select(UserSession))).all()
        assert remaining == []


def test_api_key_scope_defaults_to_viewer():
    request = ApiKeyCreateRequest(name="ci")
    assert request.scope == "viewer"


def test_api_key_scope_rejects_legacy_labels():
    with pytest.raises(ValidationError):
        ApiKeyCreateRequest(name="legacy", scope="Workspace")
