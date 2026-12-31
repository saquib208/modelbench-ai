# Local Users, Sessions & RBAC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add local user accounts with Argon2id passwords, server-side cookie sessions, enforced role-based permissions on every API route, audit actors, and admin user management in the UI.

**Architecture:** A single `Principal` resolved per request by `core/auth.py` drives every `require_permission("resource:action")` dependency. Users and sessions live in two new tables (`users`, `user_sessions`) added by Alembic migration `0004_local_auth`. `MODELBENCH_AUTH_MODE=off` (dev/test) injects a synthetic admin; production forces `local`. A Next.js route group renders the app behind an `AuthProvider` and a standalone `/login` page, while the server-side API proxy forwards session cookies instead of injecting the shared token.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, Argon2id (`argon2-cffi`), pytest/httpx, Next.js App Router, React context, TypeScript.

**Spec:** `docs/superpowers/specs/2026-12-29-local-users-rbac-design.md`

## Global Constraints

- Do **not** run `git commit` or `git push`; leave all changes uncommitted until the user explicitly confirms.
- Preserve all unrelated modified/untracked files in the working tree.
- Password policy: minimum length 12; hashes use Argon2id; never log passwords, session tokens, or raw API keys.
- Production (`MODELBENCH_ENVIRONMENT=production`) requires `MODELBENCH_API_AUTH_TOKEN` (≥32 chars) and forces `MODELBENCH_AUTH_MODE=local`; explicit `off` in production must raise a validation error.
- Development/testing default `auth_mode=off` with synthetic admin principal `{id: "local-dev", email: "dev@local", name: "Local Developer", role: "admin"}`, `auth_method="off"`.
- Session cookie name is `mb_session`; `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` in production.
- API keys: creation accepts only `admin`, `qa_engineer`, `security_reviewer`, `viewer` (default `viewer`); auth matches any `mb_` prefix (`mbk_` included) by SHA-256 hash.
- Route paths/URLs must not change when moving frontend pages into the `(app)` route group.
- Backend verification commands: `cd backend && ../.venv/bin/ruff format src tests && ../.venv/bin/ruff check src tests && ../.venv/bin/mypy && ../.venv/bin/python -m pytest -q --no-cov`.
- Frontend verification commands: `cd frontend && npx tsc --noEmit --pretty false && npm run build`.
- Install Argon2 dependency in the existing venv with `cd backend && ../.venv/bin/python -m pip install "argon2-cffi>=23.1"` and add `"argon2-cffi>=23.1"` to `backend/pyproject.toml` dependencies.

## Review Focus

- Non-GET request authenticated by session cookie with no or mismatched `Origin` → must return `403 csrf_origin_mismatch` and not mutate state (tested in Task 4).
- Demoting or deactivating the last active admin, or deactivating yourself → must fail with `409`/`422` and leave the admin active (tested in Task 3/4).
- Role change, password change/reset, or user deactivation → all existing sessions for that user must immediately return `401` (tested in Task 3/4).
- Session past idle TTL or absolute cap, or revoked → `401` and `Set-Cookie` clears `mb_session` (tested in Task 4).
- `auth_mode=off` in production → settings validation fails; dev `off` mode → frontend opens app without redirect (tested in Task 1 and verified live in Task 10).

---

### Task 1: RBAC catalog, password utilities, and auth settings

**Files:**
- Create: `backend/src/modelbench/core/rbac.py`
- Create: `backend/src/modelbench/core/passwords.py`
- Modify: `backend/src/modelbench/config.py`
- Modify: `backend/pyproject.toml`
- Test: `backend/tests/unit/test_rbac.py`
- Test: `backend/tests/unit/test_passwords.py`
- Test: `backend/tests/unit/test_config.py`

**Interfaces:**
- Consumes: existing `Settings`/`Environment`, `AppError`.
- Produces:
  - `Role(StrEnum)` with `ADMIN="admin"`, `QA_ENGINEER="qa_engineer"`, `SECURITY_REVIEWER="security_reviewer"`, `VIEWER="viewer"`.
  - `ALL_PERMISSIONS: frozenset[str]`, `ROLE_PERMISSIONS: dict[str, frozenset[str]]`, `LEGACY_KEY_SCOPES: dict[str, str]` (`{"Workspace": "admin", "CI/CD": "qa_engineer", "Read Only": "viewer"}`).
  - `role_permissions(role: str) -> frozenset[str]` (unknown role → `frozenset()`), `normalize_key_scope(scope: str) -> str` (maps legacy via `LEGACY_KEY_SCOPES`, unknown role → `Role.VIEWER.value` for auth safety), `has_permission(permissions: Iterable[str], permission: str) -> bool` (`"*"` in permissions → True), `expand_permissions(role: str) -> list[str]` (admin returns `["*"]`, others sorted explicit list).
  - `MIN_PASSWORD_LENGTH = 12`, `PasswordPolicyError(ValueError)`, `validate_password_policy(password: str) -> None`, `hash_password(password: str) -> str`, `verify_password(password: str, password_hash: str) -> bool`.
  - New `Settings` fields: `auth_mode: Literal["off", "local"] | None = None`, `session_idle_hours: int = Field(default=12, ge=1, le=168)`, `session_absolute_days: int = Field(default=7, ge=1, le=90)`, `cookie_secure: bool | None = None`, `bootstrap_admin_email: str | None = None`, `bootstrap_admin_password: str | None = None`.

- [ ] **Step 1: Write failing tests**

`tests/unit/test_rbac.py`:
```python
import pytest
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
    assert {"models:write", "datasets:write", "suites:write", "experiments:write", "reviews:write"} <= qa
    assert "security:write" not in qa
    assert "users:read" not in qa
    security = role_permissions("security_reviewer")
    assert {"security:write", "gates:write", "reports:write", "datasets:write"} <= security
    viewer = role_permissions("viewer")
    assert {"datasets:read", "experiments:read", "security:read"} <= viewer
    assert all(not permission.endswith(":write") for permission in viewer)
    assert not viewer & {"settings:read", "users:read", "api_keys:read", "audit:read"}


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
```

`tests/unit/test_passwords.py`:
```python
import pytest
from modelbench.core.passwords import (
    PasswordPolicyError,
    hash_password,
    validate_password_policy,
    verify_password,
)


def test_hash_and_verify_round_trip():
    digest = hash_password("correct horse battery staple")
    assert digest != "correct horse battery staple"
    assert digest.startswith("$argon2")
    assert verify_password("correct horse battery staple", digest)
    assert not verify_password("wrong password value", digest)


def test_verify_rejects_garbage_hash():
    assert not verify_password("anything at all", "not-a-hash")


def test_policy_requires_twelve_chars():
    validate_password_policy("twelve chars")
    validate_password_policy("123456789012")
    with pytest.raises(PasswordPolicyError):
        validate_password_policy("short")
```

Add to `tests/unit/test_config.py`:
```python
def test_production_defaults_to_local_auth(monkeypatch):
    monkeypatch.setenv("MODELBENCH_ENVIRONMENT", "production")
    monkeypatch.setenv("MODELBENCH_API_AUTH_TOKEN", "a" * 48)
    settings = Settings(_env_file=None)
    assert settings.auth_mode == "local"
    assert settings.cookie_secure is True


def test_production_rejects_auth_mode_off(monkeypatch):
    monkeypatch.setenv("MODELBENCH_ENVIRONMENT", "production")
    monkeypatch.setenv("MODELBENCH_API_AUTH_TOKEN", "a" * 48)
    monkeypatch.setenv("MODELBENCH_AUTH_MODE", "off")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_development_defaults_to_auth_mode_off():
    settings = Settings(_env_file=None)
    assert settings.auth_mode == "off"
    assert settings.cookie_secure is False


def test_bootstrap_admin_requires_email_and_password():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, bootstrap_admin_email="admin@example.com")
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            bootstrap_admin_email="admin@example.com",
            bootstrap_admin_password="short",
        )
```

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend && ../.venv/bin/python -m pytest tests/unit/test_rbac.py tests/unit/test_passwords.py tests/unit/test_config.py -q --no-cov`
Expected: FAIL with `ModuleNotFoundError: No module named 'modelbench.core.rbac'` / missing settings fields.

- [ ] **Step 3: Implement**

Install dependency and update `pyproject.toml` (`dependencies` list): add `"argon2-cffi>=23.1"`.

`core/passwords.py`: use `argon2.PasswordHasher` (defaults = Argon2id). `validate_password_policy` raises `PasswordPolicyError("Password must be at least 12 characters.")` when `len(password) < 12`. `verify_password` returns `False` on `VerifyMismatchError`, `InvalidHashError`, and `ValueError`/`TypeError`.

`core/rbac.py`: implement the exact matrix from the spec:
- `admin`: `{"*"}`
- `qa_engineer`: workspace:read; models:read/write; applications:read/write; datasets:read/write; suites:read/write; evaluators:read; experiments:read/write; reviews:read/write; security:read; gates:read; reports:read/write.
- `security_reviewer`: workspace:read; models:read; applications:read; datasets:read/write; suites:read; evaluators:read; experiments:read; reviews:read/write; security:read/write; gates:read/write; reports:read/write.
- `viewer`: all read perms except admin surfaces: workspace:read, models:read, applications:read, datasets:read, suites:read, evaluators:read, experiments:read, reviews:read, security:read, gates:read, reports:read.
- `ALL_PERMISSIONS` = union of all role sets minus `"*"`, plus admin-only perms (settings:read/write, api_keys:read/write, users:read/write, audit:read).

`config.py`: extend existing `require_token_in_production` after-validator to also resolve `auth_mode`/`cookie_secure` and validate bootstrap pair. Keep existing `api_auth_token` validation untouched.

- [ ] **Step 4: Run tests and verify pass**

Run the Step 2 command; expect all pass. Then run `../.venv/bin/ruff check src tests && ../.venv/bin/mypy`.

---

### Task 2: User/session ORM models, migration 0004, and API-key role scopes

**Files:**
- Create: `backend/src/modelbench/database/models/auth.py`
- Modify: `backend/src/modelbench/database/models/__init__.py`
- Modify: `backend/src/modelbench/database/models/workspace.py` (add `is_legacy` to `ApiKey`)
- Create: `backend/alembic/versions/0004_local_auth.py`
- Modify: `backend/src/modelbench/workspace/schemas.py`
- Modify: `backend/src/modelbench/workspace/service.py` (include `legacy` in `api_key_to_dict`)
- Test: `backend/tests/integration/test_migrations.py`
- Test: `backend/tests/unit/test_auth_models.py`

**Interfaces:**
- Consumes: `Base`, `UUIDPrimaryKeyMixin`, `TimestampMixin`, `utc_now`; `Role`/`normalize_key_scope` from Task 1.
- Produces:
  - `User` table `users`: `id` (String(36) PK via mixin), `email` String(320) unique indexed not null (stored lowercase), `name` String(160) not null, `password_hash` String(255) not null, `role` String(32) not null default `"viewer"`, `is_active` Boolean not null default True, `last_login_at` DateTime(tz) nullable, `created_at`/`updated_at` from `TimestampMixin`.
  - `UserSession` table `user_sessions`: `id` UUID PK mixin, `user_id` FK `users.id` ondelete CASCADE indexed not null, `token_hash` String(64) unique not null, `expires_at` DateTime(tz) not null, `absolute_expires_at` DateTime(tz) not null, `created_at` not null, `last_seen_at` not null, `revoked_at` nullable, `user_agent` String(255) nullable, `ip_address` String(64) nullable.
  - Export `User`, `UserSession` from `database/models/__init__.py`.
  - `ApiKey.is_legacy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default=sa.false())` — use `sqlalchemy.false()` or `text("false")`; keep default False.
  - `ApiKeyCreateRequest.scope: Literal["admin", "qa_engineer", "security_reviewer", "viewer"] = "viewer"`.
  - `api_key_to_dict` includes `"legacy": bool(key.is_legacy)`.
  - Migration `0004_local_auth` (`down_revision = "0003_suite_versions"`) creates both tables and their indexes; adds `api_keys.is_legacy` boolean default false; executes:
    ```sql
    UPDATE api_keys SET scope = 'admin', is_legacy = true WHERE scope = 'Workspace';
    UPDATE api_keys SET scope = 'qa_engineer', is_legacy = true WHERE scope = 'CI/CD';
    UPDATE api_keys SET scope = 'viewer', is_legacy = true WHERE scope = 'Read Only';
    ```
    `downgrade` drops `user_sessions`, `users`, and the `api_keys.is_legacy` column.

- [ ] **Step 1: Write failing tests**

`tests/unit/test_auth_models.py`: create a user via session against in-memory DB; assert lowercase email stored as passed, default role viewer, is_active True, session cascade delete; assert `ApiKeyCreateRequest(name="k")` defaults scope `viewer` and `ApiKeyCreateRequest(name="k", scope="Workspace")` raises `ValidationError`.

Add to `tests/integration/test_migrations.py`: after upgrade to head, assert tables `users`, `user_sessions` exist and `api_keys` has column `is_legacy`; insert legacy rows directly before upgrade? Pattern: run upgrade to `0003_suite_versions`, insert `api_keys` row with scope `'CI/CD'`, upgrade to `0004_local_auth`, assert scope `'qa_engineer'` and `is_legacy` true; run downgrade to `0003_suite_versions`, assert new tables/column gone.
```python
def test_local_auth_migration_rewrites_legacy_scopes(tmp_path):
    url = f"sqlite+aiosqlite:///{tmp_path / 'm.db'}"
    cfg = _alembic_config(url)
    command.upgrade(cfg, "0003_suite_versions")
    with sqlite3.connect(tmp_path / "m.db") as conn:
        conn.execute(
            "INSERT INTO api_keys (id, name, prefix, key_hash, scope, created_at) "
            "VALUES ('k1','CI','mbk_123456','" + "a" * 64 + "','CI/CD','2026-01-01')"
        )
    command.upgrade(cfg, "0004_local_auth")
    with sqlite3.connect(tmp_path / "m.db") as conn:
        row = conn.execute("SELECT scope, is_legacy FROM api_keys WHERE id='k1'").fetchone()
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert row == ("qa_engineer", 1)
    assert {"users", "user_sessions"} <= tables
    command.downgrade(cfg, "0003_suite_versions")
```
Adapt `_alembic_config`/URL handling to match the existing helpers in `test_migrations.py`.

Also update `tests/api/test_platform_api.py:297` `"scope": "CI/CD"` → `"scope": "qa_engineer"`, and `tests/api/test_platform_api_more.py:230` `{"name": "k1", "scope": "all"}` → `{"name": "k1", "scope": "viewer"}` with expected status 201.

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend && ../.venv/bin/python -m pytest tests/unit/test_auth_models.py tests/integration/test_migrations.py -q --no-cov`
Expected: FAIL (`ImportError` for `User`/`UserSession`, migration missing).

- [ ] **Step 3: Implement models, migration, schema/service updates**

Write `database/models/auth.py`, register imports/exports in `__init__.py`, update `ApiKey`, update `workspace/schemas.py` and `service.py`, write migration. Keep migration model types consistent with existing migrations (String(36) IDs, `sa.DateTime(timezone=True)`). Use `sa.Boolean`, `server_default=sa.false()`, named constraints matching naming convention.

- [ ] **Step 4: Run tests and verify pass**

Run Step 2 command plus full backend suite: expect all pass (existing tests updated for new scope literals). Run ruff/mypy.

---

### Task 3: Auth service, audit actor context, bootstrap seed, and CLI

**Files:**
- Create: `backend/src/modelbench/auth/__init__.py`
- Create: `backend/src/modelbench/auth/service.py`
- Create: `backend/src/modelbench/auth/schemas.py`
- Create: `backend/src/modelbench/cli.py`
- Modify: `backend/src/modelbench/core/audit.py`
- Test: `backend/tests/unit/test_audit_actor.py`
- Test: `backend/tests/integration/test_auth_service.py`

**Interfaces:**
- Consumes: Task 1 (`Role`, `role_permissions`, `expand_permissions`, `normalize_key_scope`, password helpers, settings), Task 2 models.
- Produces:
  - `AuthResult` dataclass: `user: User`, `session_token: str`, `expires_at: datetime`.
  - `hash_session_token(token: str) -> str` (SHA-256 hex).
  - `create_session(session: AsyncSession, user: User, settings: Settings, *, user_agent: str | None = None, ip_address: str | None = None) -> AuthResult`.
  - `get_user_count(session: AsyncSession) -> int`.
  - `setup_admin(session, *, email: str, name: str, password: str, settings: Settings, user_agent: str | None = None, ip_address: str | None = None) -> AuthResult` — raises `AppError(code="setup_already_completed", status_code=409)` if any users exist; validates password; lowercases/strips email; creates admin; audits `auth.setup`.
  - `authenticate_user(session, *, email: str, password: str, settings: Settings, user_agent=None, ip_address=None) -> AuthResult` — throttles 10 failed attempts per `f"{ip}:{email.lower()}"` per 60s (module-level dict), raises `AppError(code="rate_limited", status_code=429)`; generic `401 invalid_credentials` for missing/wrong password/inactive user; on success resets throttle counter, updates `last_login_at`, audits `auth.login` (and `auth.login_failed` for failures with actor `email`); returns session.
  - `resolve_session(session, token: str, settings: Settings) -> tuple[User, UserSession] | None` — hashes token, rejects missing/revoked/inactive/expired (idle `expires_at` or `absolute_expires_at` <= now), else updates `last_seen_at=now`, `expires_at=min(now + idle, absolute_expires_at)`.
  - `revoke_session(session, session_id: str) -> None`; `revoke_user_sessions(session, user_id: str, *, except_session_id: str | None = None) -> int`.
  - `change_password(session, user: User, *, current_password: str, new_password: str, settings: Settings, current_session_id: str | None) -> None` — verifies current, validates new, updates hash, revokes all other sessions; audit `auth.password_changed`.
  - `list_users(session) -> list[dict[str, Any]]` (id, email, name, role, is_active, last_login_at, created_at; never password_hash).
  - `create_user(session, *, email: str, name: str, role: str, password: str) -> User` — validates role exists in `ROLE_PERMISSIONS` and password policy; duplicate email → `AppError(code="user_exists", status_code=409)`; audit `user.created`.
  - `update_user(session, user_id: str, *, name: str | None = None, role: str | None = None, is_active: bool | None = None, acting_user_id: str | None = None) -> User` — validate role; guard: if target is active admin and change would demote or deactivate, count other active admins; if none → `AppError(code="last_admin_required", status_code=409)`; acting user cannot deactivate self (`AppError(code="cannot_deactivate_self", status_code=409)`); if role changes revoke all target sessions; audit `user.updated`.
  - `admin_reset_password(session, user_id: str, *, new_password: str) -> User` — validate, update hash, revoke all sessions; audit `user.password_reset`.
  - `seed_bootstrap_admin(database: Database, settings: Settings) -> None` — only when `settings.auth_mode == "local"`, both bootstrap fields set, and user count == 0; creates admin via service in one session; logs `bootstrap_admin_created` with email only (never password).
  - Schemas: `LoginRequest(email: EmailStr? use str + min_length=3/max_length=320, password: str)`, `SetupRequest(email: str, name: str = Field(min_length=1, max_length=160), password: str)`, `PasswordChangeRequest(current_password: str, new_password: str)`, `UserCreateRequest(email: str, name: str, role: str, password: str)`, `UserUpdateRequest(name: str | None = None, role: str | None = None, is_active: bool | None = None)`, `ResetPasswordRequest(new_password: str)`.
  - `cli.py`: `main(argv: list[str] | None = None) -> int` with subcommand `create-user --email --name --role (default viewer) --password-stdin`; uses `Settings()` and `Database(settings.database_url)`, creates user, prints `Created user <email> (<role>)`, returns 0; existing email prints error and returns 1. `python -m modelbench.cli create-user ...`.
  - Audit context: `core/audit.py` adds `_actor_var: ContextVar[str | None]`, `set_current_actor(actor: str | None) -> None`, `current_actor(default: str = "Workspace operator") -> str`; `record_audit(..., actor: str | None = None)` uses `actor or current_actor()`.

- [ ] **Step 1: Write failing tests**

`tests/unit/test_audit_actor.py`:
```python
import asyncio
import pytest
from modelbench.core.audit import current_actor, record_audit, set_current_actor


@pytest.mark.asyncio
async def test_current_actor_is_context_local(database):
    async with database.session() as session:
        set_current_actor("alice@example.com")
        entry = record_audit(session, action="test", detail="d")
        assert entry.actor == "alice@example.com"
        set_current_actor(None)
        assert current_actor() == "Workspace operator"
        entry = record_audit(session, action="test2", detail="d")
        assert entry.actor == "Workspace operator"
```
(Use fixture `database` from conftest; remove unused asyncio import.)

`tests/integration/test_auth_service.py` (use `database`, local-mode settings helper):
- setup_admin creates admin, second call raises 409.
- create_user duplicate raises 409; unknown role raises 422/`AppError`.
- authenticate_user wrong password 401; 10 failures then 11th 429; inactive user 401.
- resolve_session returns user, touches expiry; expired `expires_at` returns None; revoked returns None.
- change_password revokes other sessions, keeps current session; wrong current password 401.
- update_user demoting last active admin raises 409; self-deactivation raises 409; changing role revokes sessions; adding second admin allows demotion.
- admin_reset_password revokes all sessions.
- seed_bootstrap_admin creates admin only when no users exist and mode local; second call no-op; mode off no-op.
- list_users omits `password_hash`.

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend && ../.venv/bin/python -m pytest tests/unit/test_audit_actor.py tests/integration/test_auth_service.py -q --no-cov`
Expected: FAIL (`ModuleNotFoundError: modelbench.auth`).

- [ ] **Step 3: Implement service, schemas, audit context, CLI**

Implement exact signatures above. Use `secrets.token_urlsafe(32)` for session tokens; store only `hash_session_token`. Use UTC-aware `datetime.now(UTC)`. Services call `await session.flush()` and rely on caller session commit. Raise `AppError` with existing envelope codes. Update `record_audit` default actor handling without breaking existing callers.

- [ ] **Step 4: Run tests and verify pass**

Run Step 2 command + full backend suite (existing tests still pass via default actor). Run ruff/mypy.

---

### Task 4: Principal resolution, auth API routes, users API, workspace summary

**Files:**
- Modify: `backend/src/modelbench/core/auth.py`
- Create: `backend/src/modelbench/api/v1/auth.py`
- Modify: `backend/src/modelbench/api/v1/workspace.py` (add `summary_router`)
- Modify: `backend/src/modelbench/api/router.py` (mount auth/users/summary routers)
- Modify: `backend/src/modelbench/main.py` (startup bootstrap seed in lifespan)
- Test: `backend/tests/api/test_local_auth.py`
- Modify: `backend/tests/api/test_auth.py` (existing production tests must still pass)

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces:
  - `Principal` dataclass in `core/auth.py`: `kind: Literal["user", "api_key", "service"]`, `id: str`, `label: str` (email/key name/service token), `name: str`, `role: str`, `permissions: frozenset[str]`, `auth_method: Literal["session", "bearer", "api_key", "off"]`, `session_id: str | None = None`.
  - `SESSION_COOKIE = "mb_session"`.
  - Public paths: `/health`, `/ready`, `/auth/status`, `/auth/login`, `/auth/setup`.
  - `get_principal(request: Request) -> Principal` (reads `request.state.principal`, 401 if absent).
  - `require_api_auth(request: Request, response: Response) -> None` (existing name kept):
    - OPTIONS → return; public path → return.
    - `auth_mode == "off"` → synthetic admin principal, `set_current_actor("local-dev")`.
    - `local`: resolve session cookie first (`resolve_session`), on valid session enforce CSRF for non-GET (`Origin` header must equal request origin `request.url.scheme://request.url.netloc` or be in `settings.cors_origins`; else `AppError("Request origin is not allowed.", code="csrf_origin_mismatch", status_code=403)`), set principal, `set_current_actor(user.email)`. Invalid/expired session → delete `mb_session` cookie on response and raise `401 authentication_required`.
    - `Authorization: Bearer` matching `api_auth_token` via `hmac.compare_digest` → service admin principal, actor `service-token`.
    - `Authorization: Bearer` or `X-API-Key` starting with `mb_` → lookup `ApiKey` by SHA-256 hash, not revoked → role `normalize_key_scope(key.scope)`, permissions `role_permissions(role)`, update `last_used_at`, commit via session, principal `kind="api_key"`, actor `f"api-key:{key.name}"`.
    - else `401` (`authentication_required` when missing, `invalid_credentials` when supplied but invalid).
  - `require_permission(permission: str) -> Callable[..., Awaitable[None]]`: dependency reads principal, if not `has_permission` raises `AppError(f"Permission '{permission}' is required.", code="permission_denied", status_code=403)`. Set attribute `dependency.required_permission = permission` for the Task 5 sweep test.
  - `require_any_permission(*permissions: str)` (passes if any; attribute `required_permission = permissions[0]`).
  - `principal_payload(principal: Principal) -> dict[str, Any]` returns `{"kind": principal.kind, "user": {"id": principal.id, "email": principal.label if principal.kind == "user" else None, "name": principal.name}, "role": principal.role, "permissions": sorted(principal.permissions) if "*" not in principal.permissions else ["*"], "auth_method": principal.auth_method}`.
  - API routes in `api/v1/auth.py`:
    - `auth_router = APIRouter(prefix="/auth", tags=["auth"])`
    - `GET /auth/status` → `{"setup_required": bool, "auth_mode": "local" | "off"}` (setup_required false when off).
    - `POST /auth/setup` → calls `setup_admin`, sets cookie via helper `_set_session_cookie(response, result, settings)`, returns payload with status 201. Public path; after first user returns 409 via service.
    - `POST /auth/login` → `authenticate_user`, sets cookie, returns payload. Public path.
    - `POST /auth/logout` → revokes principal.session_id if present, deletes cookie, returns `{"ok": True}`.
    - `GET /auth/me` → `principal_payload(get_principal(request))`.
    - `POST /auth/password` → requires user principal; calls `change_password`; returns `{"ok": True}`.
    - `users_router = APIRouter(prefix="/users", tags=["users"])`: GET/POST/PATCH/reset-password/revoke-sessions; router-level read dependency users:read and write dependencies users:write; maps service dicts/users to payloads.
    - Cookie helper: `response.set_cookie(key=SESSION_COOKIE, value=token, httponly=True, samesite="lax", secure=bool(settings.cookie_secure), path="/", max_age=settings.session_absolute_days * 86400)`; logout uses `delete_cookie(key=SESSION_COOKIE, path="/", secure=bool(settings.cookie_secure), httponly=True, samesite="lax")`.
  - `workspace.py`: `summary_router = APIRouter(prefix="/workspace", tags=["workspace"])`; `GET /workspace/summary` requires `workspace:read`, returns `{"workspace_name": <stored general workspace_name or default>}` using `service.get_workspace_summary(session, settings)` (new service function reading stored general section).
  - `router.py`: include `auth_router`, `users_router`, `summary_router`. Global `api_router` dependency remains `Depends(require_api_auth)`.
  - `main.py` lifespan: before `yield`, call `await seed_bootstrap_admin(app.state.database, resolved?)` — use closure over `app` and `app.state.settings`; catch exceptions? Do not swallow auth/bootstrap failures during startup except `OperationalError`? Spec: creates idempotently; let DB errors propagate in production (migrate runs first). Log only email.

- [ ] **Step 1: Write failing tests**

`tests/api/test_local_auth.py` helper:
```python
def local_settings(**overrides):
    base = dict(
        _env_file=None,
        environment=Environment.PRODUCTION,
        database_url="postgresql+asyncpg://localhost:5432/modelbench",
        log_level="CRITICAL",
        api_auth_token="s" * 48,
        auth_mode="local",
        rate_limit_per_minute=0,
        cors_origins=["http://test"],
        cookie_secure=False,
    )
    base.update(overrides)
    return Settings(**base)
```
Fixture builds `create_app(local_settings(), database=database)` and `httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test")`.

Tests:
- `test_status_reports_setup_required_then_false`: GET `/api/v1/auth/status` → setup_required true; POST `/api/v1/auth/setup` 201 with cookie; status now false; second setup 409 `setup_already_completed`.
- `test_login_logout_and_me`: create admin via setup; logout with Origin header clears cookie; login wrong password 401 `invalid_credentials`; login correct 200 sets `mb_session`; GET `/auth/me` returns admin role, `permissions == ["*"]`, `auth_method == "session"`; after logout me 401.
- `test_session_cookie_flags`: setup response `set-cookie` contains `HttpOnly`, `SameSite=lax`, `Path=/`; with `cookie_secure=True` contains `Secure`.
- `test_cookie_mutation_requires_matching_origin`: PATCH `/api/v1/settings` with valid session cookie but no `Origin` → 403 `csrf_origin_mismatch`; wrong origin → 403; matching `Origin: http://test` → 200.
- `test_expired_and_revoked_sessions_rejected`: create session, expire `expires_at` in DB directly → me 401 and `set-cookie` clears `mb_session`; revoke `revoked_at` → 401.
- `test_role_change_and_inactive_revoke_sessions`: create qa user, login, admin PATCH role to viewer → old session 401; login again, deactivate → 401.
- `test_users_endpoints_admin_only_and_last_admin_guard`: viewer session GET `/api/v1/users` 403; admin lists users (no password_hash); creating duplicate 409; demote last admin 409 `last_admin_required`; self-deactivate 409.
- `test_shared_token_and_api_key_auth`: production local mode: `/api/v1/models` no auth 401; bearer service token 200; create qa key via workspace service or admin endpoint, use `Authorization: Bearer mbk_...` → GET models 200, POST datasets denied if scope viewer (use viewer key → POST `/api/v1/settings` 403); revoked key 401.
- `test_workspace_summary_all_roles`: viewer GET `/api/v1/workspace/summary` 200; GET `/api/v1/settings` 403; GET `/api/v1/evaluators` 200 (so Studio/Suites don't break).
- `test_off_mode_me_returns_synthetic_admin`: dev-mode app (testing env default off) GET `/auth/me` 200 with user id `local-dev`, role admin, permissions `["*"]`, auth_method `off`; `/auth/status` setup_required false.
- `test_bootstrap_seed_idempotent`: call `seed_bootstrap_admin` twice with same DB → one user.

Existing `tests/api/test_auth.py` production app tests must still pass (bearer service token authenticates; health/ready public; headers; docs disabled; rate limit).

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend && ../.venv/bin/python -m pytest tests/api/test_local_auth.py tests/api/test_auth.py -q --no-cov`
Expected: FAIL (missing routes / principal changes).

- [ ] **Step 3: Implement core auth, auth API, workspace summary, router mount, lifespan seed**

Rewrite `core/auth.py` around `Principal`, keep `require_api_auth` exported. Use `database.session()` carefully inside dependency. Set `request.state.principal` and audit context. Ensure `OPTIONS` skips auth/CSRF. Ensure repo paths are built from `settings.api_prefix` (e.g. `/api/v1` + `/auth/login`) so tests using prefix work; `_public_path` takes full path.

- [ ] **Step 4: Run tests and verify pass**

Run Step 2 command, then full backend suite. Run ruff/mypy.

---

### Task 5: Enforce permissions on every API router + route sweep test

**Files:**
- Modify: `backend/src/modelbench/api/v1/models.py`
- Modify: `backend/src/modelbench/api/v1/applications.py`
- Modify: `backend/src/modelbench/api/v1/datasets.py`
- Modify: `backend/src/modelbench/api/v1/evaluators.py`
- Modify: `backend/src/modelbench/api/v1/test_suites.py`
- Modify: `backend/src/modelbench/api/v1/experiments.py`
- Modify: `backend/src/modelbench/api/v1/regression.py`
- Modify: `backend/src/modelbench/api/v1/red_team.py`
- Modify: `backend/src/modelbench/api/v1/security.py`
- Modify: `backend/src/modelbench/api/v1/analytics.py`
- Modify: `backend/src/modelbench/api/v1/workspace.py`
- Modify: `backend/src/modelbench/api/v1/auth.py` (users router guards)
- Create: `backend/tests/api/test_rbac.py`

**Interfaces:**
- Consumes: `require_permission` from Task 4.
- Produces: every protected route has at least one `require_permission` dependency (`dependency.required_permission` attribute set); read endpoints use `<resource>:read`, mutating endpoints use `<resource>:write` per mapping:

| Router(s) | Read permission | Write permission |
| --- | --- | --- |
| `models.router` `/models`, `providers_router` `/providers` | `models:read` | `models:write` |
| `applications.router` `/applications`, `traces_router` `/traces` | `applications:read` | `applications:write` (all POST/PATCH/DELETE incl. test-connection/test-run/traces ingest) |
| `datasets.router` `/datasets` | `datasets:read` | `datasets:write` |
| `evaluators.router` `/evaluators` | `evaluators:read` | `evaluators:write` (PATCH + POST preview) |
| `test_suites.router` `/test-suites` | `suites:read` | `suites:write` |
| `experiments.router` `/experiments` | `experiments:read` | `experiments:write` |
| `executions_router` `/executions`, `comparisons_router` `/comparisons` | `experiments:read` | — |
| `evaluations_router` `/evaluations` | `experiments:read` | `experiments:write` (any POST) |
| `human_reviews_router` `/human-reviews` | `reviews:read` | `reviews:write` |
| `reports_router` `/reports` | `reports:read` | `reports:write` |
| `regression.router` `/release-gates` | `gates:read` | `gates:write` |
| `red_team.router` `/red-team` | `security:read` | `security:write` (POST pack import) |
| `security.router` `/security-findings` (actual prefix) | `security:read` | `security:write` |
| `analytics.router` (`/overview`, `/analytics/*`) | `workspace:read` | — |
| `settings_router` `/settings` | `settings:read` | `settings:write` |
| `api_keys_router` `/api-keys` | `api_keys:read` | `api_keys:write` |
| `audit_logs_router` `/audit-logs` | `audit:read` | — |
| `summary_router` `/workspace` | `workspace:read` | — |
| `auth_router`: `/auth/status`, `/auth/setup`, `/auth/login` public; `/auth/me`, `/auth/logout`, `/auth/password` authenticated only | — | — |
| `users_router` `/users` | `users:read` | `users:write` |
| `health.router` `/health`, `/ready` | public (no permission dependency) | — |

Router-level read guards go in `APIRouter(..., dependencies=[Depends(require_permission("<read>"))])`; write guards go in each mutating route decorator's `dependencies=[Depends(require_permission("<write>"))]`. Do not guard `/auth/me`, `/auth/logout`, `/auth/password` with a permission (global auth dependency is enough).

- [ ] **Step 1: Write failing tests**

`tests/api/test_rbac.py`:
```python
from fastapi.routing import APIRoute

PUBLIC_PATHS = {"/api/v1/health", "/api/v1/ready", "/api/v1/auth/status",
                "/api/v1/auth/login", "/api/v1/auth/setup",
                "/api/v1/auth/me", "/api/v1/auth/logout", "/api/v1/auth/password"}


def _has_permission_dependency(route: APIRoute) -> bool:
    for dep in route.dependant.dependencies:
        call = dep.call
        if getattr(call, "required_permission", None):
            return True
    return False


def test_every_protected_route_requires_a_permission(app):
    missing = []
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/v1"):
            continue
        if route.path in PUBLIC_PATHS:
            continue
        if not _has_permission_dependency(route):
            missing.append((sorted(route.methods), route.path))
    assert missing == []
```
Note: FastAPI puts router-level dependencies on each `APIRoute.dependant.dependencies`; verify and adjust traversal if nested. Then behavioral tests with users created via `auth.service.create_user` + `login` (or cookie via login):
- viewer: GET `/datasets` 200, POST `/datasets` 403, GET `/settings` 403, GET `/workspace/summary` 200, POST `/experiments` 403, import red-team pack 403.
- qa_engineer: POST `/datasets` (minimal valid payload) succeeds (201); GET `/evaluators` 200; POST `/models` allowed (not 403/401); GET `/users` 403.
- security_reviewer: POST red-team import allowed (not 403); PATCH security finding allowed (not 403); GET `/settings` 403.
- admin: GET `/settings` 200, GET `/api-keys` 200, GET `/audit-logs` 200, GET `/users` 200.
- API key scope: viewer-scoped key user via Bearer gets 403 on POST dataset and 200 on GET datasets.
- Audit actor: after qa user creates a dataset, `audit_logs` latest matching row has `actor == qa.email` (query DB directly or admin GET `/audit-logs`).

- [ ] **Step 2: Run test and verify failure**

Run: `cd backend && ../.venv/bin/python -m pytest tests/api/test_rbac.py -q --no-cov`
Expected: FAIL with a list of routes missing permission dependencies (and 403 assertions failing).

- [ ] **Step 3: Add guards to all routers**

Apply the mapping table; make sure request smoke tests still pass for off-mode dev (synthetic admin has `*`). Add `Depends` imports where needed. Update any existing test expecting 403-free access in production mode? Existing production tests in `tests/api/test_auth.py` only hit `/models` with service token (admin) — fine. Existing `tests/api/test_local_auth.py` viewer checks settings 403 — aligns.

- [ ] **Step 4: Run tests and verify pass**

Run: `cd backend && ../.venv/bin/python -m pytest tests/api/test_rbac.py tests/api/test_local_auth.py -q --no-cov` then full suite + ruff/mypy.

---

### Task 6: Deployment configs, env examples, and production docs

**Files:**
- Modify: `.env.example`
- Modify: `backend/.env.example`
- Modify: `docker-compose.yml`
- Modify: `docs/operations/production-deployment.md`
- Modify: `README.md`
- Test: `backend/tests/unit/test_config.py` (if extra assertions needed)

**Interfaces:**
- Consumes: Task 1 settings fields.
- Produces: documented/configured env vars `MODELBENCH_AUTH_MODE=local`, `MODELBENCH_SESSION_IDLE_HOURS=12`, `MODELBENCH_SESSION_ABSOLUTE_DAYS=7`, `MODELBENCH_COOKIE_SECURE=true`, optional `MODELBENCH_ADMIN_EMAIL`, `MODELBENCH_ADMIN_PASSWORD`; compose backend environment passes them through; frontend no longer needs `MODELBENCH_API_AUTH_TOKEN` (remove or comment it out with explanation that browser auth uses session cookies; token stays on backend for service calls).

- [ ] **Step 1: Update env examples and compose**

`.env.example`: add auth vars near existing `MODELBENCH_API_AUTH_TOKEN`/`MODELBENCH_REQUIRE_AUTH`; comment that `MODELBENCH_AUTH_MODE=local` is forced in production and dev default is `off`; bootstrap admin optional with note "only used when users table is empty; prefer first-run setup page".
`backend/.env.example`: same keys for local dev (`MODELBENCH_AUTH_MODE=off`, commented local example).
`docker-compose.yml` backend env: `MODELBENCH_AUTH_MODE: ${MODELBENCH_AUTH_MODE:-local}`, session ttl vars, `MODELBENCH_COOKIE_SECURE: ${MODELBENCH_COOKIE_SECURE:-true}`, optional `MODELBENCH_ADMIN_EMAIL`, `MODELBENCH_ADMIN_PASSWORD`; remove `MODELBENCH_API_AUTH_TOKEN` from frontend service env if present (keep `MODELBENCH_API_ORIGIN`).

- [ ] **Step 2: Validate compose config**

Run: `cd /Users/saquib/PycharmProjects/modelbench-ai && POSTGRES_PASSWORD=testpass MODELBENCH_API_AUTH_TOKEN=$(python3 -c "print('a'*48)") docker compose config --quiet`
Expected: exit 0.

- [ ] **Step 3: Update docs**

`docs/operations/production-deployment.md`: replace shared-token-for-browser description with local users/sessions; document first-run setup at `https://<domain>/login`, bootstrap env alternative, session env vars, cookie Secure requirement (TLS), permission matrix summary, API-key role scopes + legacy migration, rate-limit note, and service token usage (automation only, admin). Update verification curls to include cookie/login flow or bearer service token. `README.md` production deployment bullets: add local auth/RBAC summary and change "Remaining..." to remove SSO? Keep SSO/multi-tenant as remaining; mention local users/RBAC implemented.

- [ ] **Step 4: Documentation sanity check**

Run `grep -n "MODELBENCH_AUTH_MODE\|MODELBENCH_ADMIN" .env.example backend/.env.example docker-compose.yml docs/operations/production-deployment.md` and confirm all files mention them consistently.

---

### Task 7: Frontend proxy, API client auth methods, route group, AuthProvider, login page

**Files:**
- Modify: `frontend/src/app/api/v1/[...path]/route.ts`
- Modify: `frontend/src/lib/api.ts`
- Modify: `frontend/src/lib/types.ts` (add `PrincipalPayload` type if needed)
- Modify: `frontend/src/app/layout.tsx`
- Create: `frontend/src/app/(app)/layout.tsx`
- Move: all app page directories + `frontend/src/app/page.tsx` into `frontend/src/app/(app)/` (URLs unchanged)
- Create: `frontend/src/features/auth/auth-provider.tsx`
- Create: `frontend/src/features/auth/login-screen.tsx`
- Create: `frontend/src/app/login/page.tsx`
- Create: `frontend/src/components/ui/permission-button.tsx` (needed by Task 8; can be created there instead)

**Interfaces:**
- Consumes: backend `/api/v1/auth/*`, `/api/v1/workspace/summary`.
- Produces:
  - Proxy route: remove `AUTH_TOKEN` injection; forward `Cookie`, `Authorization`, `X-API-Key`, `Origin` (already copied unless hop-by-hop); copy upstream `Set-Cookie` headers via `upstream.headers.getSetCookie?.()` (fallback `get("set-cookie")`) while skipping hop-by-hop headers; keep 502 error shape.
  - `api.auth`: `status()`, `setup(payload)`, `login(payload)`, `logout()`, `me()`, `changePassword(payload)`; `api.users`: `list()`, `create(payload)`, `update(id, payload)`, `resetPassword(id, payload)`, `revokeSessions(id)`; `api.workspaceSummary(): Promise<{workspace_name: string}>` (request `/workspace/summary`).
  - `request()` in `api.ts`: when `response.status === 401` and path is not one of `/auth/status`, `/auth/login`, `/auth/setup`, `/auth/me` and `typeof window !== "undefined"`, dispatch `window.dispatchEvent(new Event("modelbench:unauthorized"))` before throwing `ApiError`.
  - `PrincipalPayload`: `{kind: "user"|"api_key"|"service"; user: {id: string; email: string | null; name: string}; role: string; permissions: string[]; auth_method: string}`.
  - `AuthProvider` context (`useAuth()`): `{ready, authMode, setupRequired, principal, can(permission: string): boolean, login(email, password): Promise<void>, setup(email, name, password): Promise<void>, logout(): Promise<void>, refresh(): Promise<{setupRequired: boolean; principal: PrincipalPayload | null}>}`. Boot: call `api.auth.status()`; if `auth_mode === "off"` call `api.auth.me()` and set synthetic principal; if local call `api.auth.me()` catching 401 → principal null; set ready true. Listen for `modelbench:unauthorized`: in local mode clear principal and `router.replace("/login")` if pathname !== "/login" (use `usePathname`/`useRouter`; only call router inside provider mounted in root layout; guard when pathname is `/login`). `can` returns false if principal null; true if permissions includes `"*"` or permission.
  - Root layout: `<ToastProvider><AuthProvider>{children}</AuthProvider></ToastProvider>` (remove `AppShell` from root). `(app)/layout.tsx`: server component rendering `<AppShell>{children}</AppShell>`.
  - `LoginScreen`: standalone card; if ready && principal → `router.replace("/overview")` in effect. If `authMode === "off"` show note + link to `/overview`. If `setupRequired` show first-run "Create admin account" form (name, email, password min 12) calling `setup()` then `router.replace("/overview")`; else email/password form calling `login()` then `router.replace("/overview")`. Show generic error from `ApiError.message`. Use existing UI components (`Card`, `Button`, `Input`, `FormField`) and tokens.
  - `login/page.tsx`: renders `<LoginScreen />` (client component).

- [ ] **Step 1: Move pages into route group (URLs unchanged)**

Run:
```bash
cd frontend/src/app
mkdir -p "(app)"
git mv 2>/dev/null || true
for d in agent-testing applications benchmark-studio comparisons datasets evaluators executions human-review models overview performance-cost rag-testing regression-gates reports security-red-team settings test-suites; do mv "$d" "(app)/"; done
mv page.tsx "(app)/page.tsx"
```
Keep `error.tsx`, `loading.tsx`, `not-found.tsx`, `globals.css`, `layout.tsx`, `icon.svg` at root. Create `(app)/layout.tsx` and update root `layout.tsx`.

- [ ] **Step 2: Update proxy and API client**

Implement proxy cookie/header forwarding (no token injection) and the `api.auth`, `api.users`, `api.workspaceSummary` methods plus 401 event dispatch. Add `PrincipalPayload` type if useful.

- [ ] **Step 3: Implement AuthProvider and login UI**

Implement `auth-provider.tsx`, `login-screen.tsx`, `app/login/page.tsx` per interfaces above. Ensure `AuthProvider` does not call `useRouter` outside app router context (it is inside root layout, fine in App Router). Avoid redirect loops on `/login`.

- [ ] **Step 4: Verify typecheck and build**

Run: `cd frontend && npx tsc --noEmit --pretty false && npm run build`
Expected: clean, same route list as before plus `/login`.

---

### Task 8: Shell user menu, permission-gated navigation and mutation controls

**Files:**
- Create: `frontend/src/components/ui/permission-button.tsx`
- Modify: `frontend/src/components/ui/index.ts` (export if barrel exists)
- Modify: `frontend/src/lib/navigation.ts` (add `requiredPermission?: string` to `AppRoute`; Settings route gets `requiredPermission: "settings:read"`)
- Modify: `frontend/src/components/layout/sidebar.tsx` (filter routes via `useAuth().can`, hide empty groups)
- Modify: `frontend/src/components/layout/topbar.tsx` (workspace summary, user name/role, sign out)
- Modify: feature screens for mutation gating (list below)
- Test: live smoke in Task 10; frontend typecheck/build.

**Interfaces:**
- Consumes: `useAuth()` from Task 7.
- Produces:
  - `PermissionButton`: props extend `ComponentProps<typeof Button>` plus `permission: string`; if `can(permission)` false renders `<Button {...props} disabled title={`Requires ${permission}`} />`; else renders normal `<Button>`.
  - Topbar: replace `api.settings.get()` with `api.workspaceSummary()` (fallback `WORKSPACE_NAME`); account menu shows `principal.user.name`, role badge, and "Sign out" button when `authMode === "local" && principal`, calling `logout()` then `router.push("/login")`; workspace settings link only rendered when `can("settings:read")`; `authMode === "off"` shows "Local Developer · admin" and no sign out.
  - Sidebar nav filters out routes where `route.requiredPermission && !can(route.requiredPermission)`; a group with zero routes is omitted.
  - Direct URL to `/settings` for non-admin: `SettingsScreen` renders `<EmptyState title="Access denied" description="Your role does not include workspace settings access." />` when `!can("settings:read")`.

- [ ] **Step 1: Implement `PermissionButton` and navigation filtering**

Create component and export; add `requiredPermission` to `AppRoute`; filter in `SidebarPanel` (including mobile navigation if it reuses `SidebarPanel`).

- [ ] **Step 2: Update Topbar to use auth + workspace summary**

Wire `useAuth()`; remove unused settings fetch; preserve existing workspace menu styling/behavior; add sign-out action and user identity in account menu.

- [ ] **Step 3: Gate mutation actions in feature screens**

Use `PermissionButton` or `useAuth().can(...)` to disable/gate actions:
- `frontend/src/features/models/*` (models screen): register/edit/delete/test buttons → `models:write`.
- `frontend/src/features/applications/*`: connect/edit/delete/test buttons → `applications:write`.
- `frontend/src/features/datasets/*`: create/import/edit/delete/duplicate/add-case buttons → `datasets:write`.
- `frontend/src/features/test-suites/*`: create/edit/delete/duplicate → `suites:write`.
- `frontend/src/features/evaluators/*`: edit threshold/preview → `evaluators:write`.
- `frontend/src/features/benchmark-studio/*`: launch/run experiment → `experiments:write`.
- `frontend/src/features/executions/*` and `human-review/*`: review create/adjudicate actions → `reviews:write`.
- `frontend/src/features/security-red-team/*`: finding update/retest, pack import/open-in-studio actions that mutate → `security:write`.
- `frontend/src/features/regression-gates/*`: create/update/evaluate/delete → `gates:write`.
- `frontend/src/features/reports/*`: generate/delete → `reports:write`.
- `frontend/src/features/settings/settings-screen.tsx`: settings guard + Users/API-key actions only reachable for admins (Task 9).
Use actual feature file names discovered under each directory (e.g. `*-screen.tsx`); wrap existing `Button` usages that trigger mutations; leave all read-only navigation/filters untouched. Where an action is an icon button, pass `disabled={!can(...)}` and `title={`Requires <permission>`}`.

- [ ] **Step 4: Verify typecheck and build**

Run: `cd frontend && npx tsc --noEmit --pretty false && npm run build`
Expected: clean.

---

### Task 9: Settings Users & Roles management and API-key role select

**Files:**
- Create: `frontend/src/features/settings/users-roles-panel.tsx`
- Modify: `frontend/src/features/settings/settings-screen.tsx`
- Modify: `frontend/src/features/settings/api-keys-panel.tsx` if separate; otherwise settings screen API keys tab
- Test: frontend typecheck/build; live smoke in Task 10.

**Interfaces:**
- Consumes: `api.users.*`, `useAuth()`, existing UI components (`Badge`, `Button`, `Card`, `EmptyState`, `FormField`, `Input`, `Select`, `Table` primitives, `Dialog` if present).
- Produces:
  - `UsersRolesPanel` component: fetches `api.users.list()` (and existing role metadata via settings data if passed as `roles` prop); renders 4 role cards with name/description/permissions and member counts computed from users; renders a users table (Name, Email, Role, Status, Last login, Actions). "Add user" form (name, email, role select, initial password min 12) → POST user, toast/error, reload. Row actions: role select change → PATCH; "Deactivate"/"Activate" → PATCH `is_active`; "Reset password" opens inline form/dialog with new password → POST reset-password; "Revoke sessions" → POST revoke-sessions. Show backend error messages (e.g. last admin guard) in alert status region. Never display password fields prefilled; clear after submit.
  - `SettingsScreen`: tab label `"Users & Roles"` with value `"users"` replacing old `"roles"` tab (render `<UsersRolesPanel roles={roles} />`); remove static roles grid. API keys tab: `keyScope` default `"viewer"`; scope select options `viewer`, `qa_engineer`, `security_reviewer`, `admin` with readable labels; key table shows a `Legacy full access` badge when `key.legacy` is true; preserve one-time secret display and revoke actions. Ensure `SettingsScreen` access guard from Task 8 remains.

- [ ] **Step 1: Implement UsersRolesPanel**

Write component per interface; use `useApi`/local state reload after mutations; format dates with existing `formatDate`; accessible labels on inputs/buttons, status/alert regions as used elsewhere in settings screen.

- [ ] **Step 2: Wire into SettingsScreen and update API key scope UI**

Replace roles TabPanel, update tabs list, default key scope, options, and legacy badge. Remove unused imports/variables.

- [ ] **Step 3: Verify typecheck and build**

Run: `cd frontend && npx tsc --noEmit --pretty false && npm run build`
Expected: clean.

---

### Task 10: Full verification, migration check, and live smoke

**Files:** none (verification only; fix failures in owning files).

**Interfaces:** none.

- [ ] **Step 1: Backend quality gates**

Run:
```bash
cd /Users/saquib/PycharmProjects/modelbench-ai/backend
../.venv/bin/ruff format src tests
../.venv/bin/ruff check src tests
../.venv/bin/mypy
../.venv/bin/python -m pytest -q --no-cov
```
Expected: `All checks passed!`, `Success: no issues found in N source files`, all tests pass (existing 126 + new tests).

- [ ] **Step 2: Frontend quality gates**

Run:
```bash
cd /Users/saquib/PycharmProjects/modelbench-ai/frontend
npx tsc --noEmit --pretty false
npm run build
```
Expected: clean build, routes include `/login` and all previous URLs.

- [ ] **Step 3: Compose config + migration sanity**

Run:
```bash
cd /Users/saquib/PycharmProjects/modelbench-ai
POSTGRES_PASSWORD=testpass MODELBENCH_API_AUTH_TOKEN=$(python3 -c "print('a'*48)") docker compose config --quiet
cd backend && ../.venv/bin/python -m pytest tests/integration/test_migrations.py -q --no-cov
```
Expected: both exit 0.

- [ ] **Step 4: Live smoke (restart frontend after proxy change)**

With frontend (`npm run dev`) and backend (`uvicorn ...`) running in local mode or dev off mode, verify via curl/browser:
- Dev off mode: load `http://localhost:3000/` → goes to overview without login; `/api/v1/auth/me` returns `auth_method: "off"`.
- Local mode (temporary restart with `MODELBENCH_AUTH_MODE=local` and empty users): `http://localhost:3000/login` shows Create admin form; create admin → enters app; reload keeps session; sign out → login page; wrong password shows error; viewer user cannot see Settings/API keys or mutate datasets; admin creates user, changes role, resets password, revokes sessions; created viewer API key gets 403 on `POST /api/v1/datasets` and 200 on `GET /api/v1/datasets`; `curl` `/api/v1/models` unauthenticated returns 401.
- Confirm no `mb_session` value is logged in server output.

- [ ] **Step 5: Report**

Summarize changed files, test counts, and any remaining caveats; do not commit/push.
