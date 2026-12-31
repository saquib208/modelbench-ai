from modelbench.core.rbac import (
    ALL_PERMISSIONS,
    LEGACY_KEY_SCOPES,
    Role,
    expand_permissions,
    has_permission,
    normalize_key_scope,
    role_permissions,
)


def test_admin_has_wildcard():
    assert expand_permissions("admin") == ["*"]
    assert has_permission(role_permissions("admin"), "users:write")


def test_role_permissions_match_matrix():
    qa = role_permissions(Role.QA_ENGINEER)
    assert {
        "models:write",
        "datasets:write",
        "suites:write",
        "experiments:write",
        "reviews:write",
    } <= qa
    assert "security:write" not in qa
    assert "users:read" not in qa
    security = role_permissions("security_reviewer")
    assert {"security:write", "gates:write", "reports:write", "datasets:write"} <= security
    viewer = role_permissions("viewer")
    assert {"datasets:read", "experiments:read", "security:read"} <= viewer
    assert all(not permission.endswith(":write") for permission in viewer)
    assert not viewer & {"settings:read", "users:read", "api_keys:read", "audit:read"}


def test_access_request_permissions_are_admin_only():
    assert has_permission(role_permissions("admin"), "access_requests:read")
    assert has_permission(role_permissions("admin"), "access_requests:write")
    for role in ("qa_engineer", "security_reviewer", "viewer"):
        assert not has_permission(role_permissions(role), "access_requests:read")
        assert not has_permission(role_permissions(role), "access_requests:write")


def test_all_permissions_covers_roles():
    for role in (Role.QA_ENGINEER, Role.SECURITY_REVIEWER, Role.VIEWER):
        assert role_permissions(role) <= ALL_PERMISSIONS


def test_legacy_scopes_map_safely():
    assert normalize_key_scope("Workspace") == "admin"
    assert normalize_key_scope("CI/CD") == "qa_engineer"
    assert normalize_key_scope("Read Only") == "viewer"
    assert normalize_key_scope("viewer") == "viewer"
    assert normalize_key_scope("bogus") == "viewer"
    assert set(LEGACY_KEY_SCOPES) == {"Workspace", "CI/CD", "Read Only"}
    assert not has_permission(role_permissions("unknown"), "datasets:read")
