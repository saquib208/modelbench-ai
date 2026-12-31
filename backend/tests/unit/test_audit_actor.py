from modelbench.core.audit import current_actor, record_audit, set_current_actor


async def test_current_actor_is_context_local(database):
    async with database.session() as session:
        set_current_actor("alice@example.com")
        entry = record_audit(session, action="test", detail="d")
        assert entry.actor == "alice@example.com"
        set_current_actor(None)
        assert current_actor() == "Workspace operator"
        entry = record_audit(session, action="test2", detail="d")
        assert entry.actor == "Workspace operator"
