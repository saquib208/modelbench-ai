# Local Users, Sessions & RBAC Design

**Date:** 2026-12-29
**Status:** Draft for user approval
**Decision:** User selected option **2. Local users + sessions** over OIDC/SSO and reverse-proxy identity headers.

## Intent

Replace the single shared API token as the only human access path with real user accounts, server-side sessions, and enforced role-based access control. An admin can create users, assign one of four roles, and deactivate or reset them. Every API route and mutating UI action is gated by an explicit permission. Audit logs record the real user instead of a generic operator.

## Roles and permissions

Roles stay fixed in code (no custom-role editor in v1) and align with the existing Settings → Roles cards. The full permission catalog and route→permission map live in one module (`backend/src/modelbench/core/rbac.py`).

### Permission matrix

| Permission | admin | qa_engineer | security_reviewer | viewer |
| --- | :-: | :-: | :-: | :-: |
| `workspace:read` (overview, analytics, workspace summary) | ✓ | ✓ | ✓ | ✓ |
| `workspace:write` (settings) | ✓ | | | |
| `models:read` (models, providers) | ✓ | ✓ | ✓ | ✓ |
| `models:write` (register/edit/test models) | ✓ | ✓ | | |
| `applications:read` | ✓ | ✓ | ✓ | ✓ |
| `applications:write` (connect/test/ingest traces) | ✓ | ✓ | | |
| `datasets:read` | ✓ | ✓ | ✓ | ✓ |
| `datasets:write` (create/edit/import/export) | ✓ | ✓ | ✓ | |
| `suites:read` | ✓ | ✓ | ✓ | ✓ |
| `suites:write` | ✓ | ✓ | | |
| `evaluators:read` | ✓ | ✓ | ✓ | ✓ |
| `evaluators:write` (thresholds/config) | ✓ | | | |
| `experiments:read` (experiments, executions, evaluations, comparisons) | ✓ | ✓ | ✓ | ✓ |
| `experiments:write` (create/edit/run/cancel/delete) | ✓ | ✓ | | |
| `reviews:read` | ✓ | ✓ | ✓ | ✓ |
| `reviews:write` (human review/adjudicate) | ✓ | ✓ | ✓ | |
| `security:read` (findings, red-team overview/packs) | ✓ | ✓ | ✓ | ✓ |
| `security:write` (finding triage/retest, red-team import) | ✓ | | ✓ | |
| `gates:read` | ✓ | ✓ | ✓ | ✓ |
| `gates:write` (create/update/evaluate/delete gates) | ✓ | | ✓ | |
| `reports:read` | ✓ | ✓ | ✓ | ✓ |
| `reports:write` (generate/delete reports) | ✓ | ✓ | ✓ | |
| `settings:read` / `settings:write` | ✓ | | | |
| `api_keys:read` / `api_keys:write` | ✓ | | | |
| `users:read` / `users:write` | ✓ | | | |
| `audit:read` | ✓ | | | |

- `admin` holds `*` (every permission). Every other role is the explicit list above; `viewer` is read-only on the testing/review/report surfaces and does **not** see admin-only Settings, API keys, users, or audit logs.
- **Authorization dependency**: `require_permission("datasets:write")` (and `require_any_permission(...)` where needed) on routes. Router-level defaults: every `GET` defaults to the matching `*:read`; every mutating route declares its `*:write` permission. Full `GET/PATCH /settings`, API keys, users, and audit logs are admin-only. `GET /workspace/summary` (workspace name only) is available to any authenticated user for the topbar. Health/ready and auth endpoints are the only unauthenticated routes (auth setup is conditional).
- **API keys**: `ApiKey.scope` becomes an enforced role key. New keys accept only `admin`, `qa_engineer`, `security_reviewer`, `viewer` (default `viewer`); keys inherit exactly that role's permissions. Migration `0004` rewrites existing legacy values: `Workspace` → `admin`, `CI/CD` → `qa_engineer`, `Read Only` → `viewer`. Key auth matches `mbk_...` (any `mb_` prefix) by hash. The UI labels legacy-migrated keys "Legacy full access" so admins can rotate them.
- The shared `MODELBENCH_API_AUTH_TOKEN` remains as a **service/bootstrap credential** with `admin` permissions for automation/bootstrap. The frontend proxy never injects it for browser requests.

### Existing route coverage the matrix resolves

- `GET /evaluators` and `GET /evaluators/{key}` → `evaluators:read` (all roles), so Benchmark Studio, Test Suites, and Human Review keep working.
- `PATCH /evaluators/{key}` and `POST /evaluators/{key}/preview` → `evaluators:write` (admin).
- Model register/edit/test → `models:write` (admin, qa_engineer).
- `POST /red-team/packs/{key}/import` → `security:write` (admin and security_reviewer can import red-team datasets; viewer cannot).
- Report generate/delete → `reports:write` (admin, qa_engineer, security_reviewer).
- Trace ingest (`POST /applications/{id}/traces[/batch]`) → `applications:write`.
- Analytics endpoints → `workspace:read`.
- Settings, API keys, audit logs → admin-only as above; topbar uses `/workspace/summary`.

## Identity model

### Tables (Alembic migration `0004_local_auth`)

- `users`: `id` UUID PK, `email` (lowercased, unique, indexed), `name`, `password_hash`, `role` (string role key), `is_active` bool, `created_at`, `updated_at`, `last_login_at`.
- `user_sessions`: `id` UUID PK, `user_id` FK → `users.id` (cascade delete), `token_hash` (SHA-256, unique), `expires_at`, `absolute_expires_at`, `created_at`, `last_seen_at`, `revoked_at`, `user_agent` (truncated), `ip_address` (truncated).

No plaintext password, session token, or raw key is stored. Password hashing uses Argon2id (`argon2-cffi` added to backend dependencies). Password policy: minimum 12 characters.

### Principal

A single `Principal` object is resolved per request and stored on `request.state.principal`:

- `kind`: `user` | `api_key` | `service`
- `id`, `email`/`label`, `name`, `role`, `permissions: frozenset[str]`
- `auth_method`: `session` | `bearer` | `api_key` | `off`
- `session_id` (for session auth)

Resolution order in the auth dependency:
1. Public routes (`/health`, `/ready`, `/auth/status`, `/auth/login`, and `/auth/setup` while no users exist) pass through.
2. Session cookie → hash lookup → active user, non-revoked, non-expired session (touch `last_seen_at`; sliding expiry capped by absolute expiry).
3. `Authorization: Bearer <token>` → matching `MODELBENCH_API_AUTH_TOKEN` becomes a `service` admin principal; `mbk_...` (`mb_...`) keys resolve to `api_key` with the key's role.
4. Otherwise `401 authentication_required`.
5. Inactive/expired/revoked session → `401`, cookie cleared.

Development/testing default: when `MODELBENCH_AUTH_MODE=off` (default in development/testing), no login is required and requests get an implicit `admin` principal so existing local workflows and tests keep working. Production forces `MODELBENCH_AUTH_MODE=local`; startup validation rejects `off` in production. `MODELBENCH_API_AUTH_TOKEN` remains required in production per existing validation.

**`auth_mode=off` contract:** `/auth/me` returns `200` with a synthetic user `{id: "local-dev", email: "dev@local", name: "Local Developer", role: "admin"}`, `permissions: ["*"]`, `auth_method: "off"`. `/auth/status` returns `{setup_required: false, auth_mode: "off"}`. The frontend boots straight into the app (no redirect, no sign-out control; topbar shows "Local Developer · admin").

### Sessions

- Login creates a random 32-byte URL-safe token; only its SHA-256 hash is stored.
- Cookie `mb_session`: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` when `cookie_secure` (default true in production) and set/cleared on the frontend origin via the proxy.
- Sliding idle TTL `MODELBENCH_SESSION_IDLE_HOURS` (default 12) and absolute cap `MODELBENCH_SESSION_ABSOLUTE_DAYS` (default 7). Revoking a user, changing their role, or changing/resetting their password revokes all their sessions.
- CSRF: state-changing requests authenticated by cookie must send an `Origin` matching configured CORS origins or the request host; missing/mismatched origin on non-GET cookie requests returns `403 csrf_origin_mismatch`. Bearer/API-key requests are exempt. CORS remains closed by default.

### Auth API (`/api/v1/auth`)

- `GET /auth/status` — public; returns `{setup_required: bool, auth_mode: "local" | "off"}`.
- `POST /auth/setup` — public **only while `users` is empty**; creates the first `admin` (email, name, password), starts a session, returns principal. After the first user exists it returns `409 setup_already_completed`.
- `POST /auth/login` — email + password; constant-time verification, generic `invalid_credentials` error, per-IP/email throttling (10 failed attempts/minute), starts session, sets cookie, updates `last_login_at`, audits login.
- `POST /auth/logout` — revokes current session, clears cookie.
- `GET /auth/me` — returns `{user, role, permissions, auth_method}`; `401` if anonymous (synthetic admin when `auth_mode=off`).
- `POST /auth/password` — authenticated user changes own password (current + new); revokes other sessions.
- Admin-only user management (`users:read`/`users:write`):
  - `GET /users` — list users with role, active status, last login.
  - `POST /users` — create user (email, name, role, initial password; password policy enforced).
  - `PATCH /users/{id}` — change name/role/active. Guard: cannot demote/deactivate the last active admin; cannot deactivate yourself.
  - `POST /users/{id}/reset-password` — admin sets a temporary password and revokes that user's sessions.
  - `POST /users/{id}/revoke-sessions` — force logout.
- All responses use the existing `{"error": {...}}` envelope and existing exception handlers.

### Bootstrap admin

1. **UI first-run**: If `/auth/status` reports `setup_required`, `/login` renders a "Create admin account" form calling `POST /auth/setup`. On success the frontend refreshes `/auth/me` using the new session and navigates into the app (no redundant login).
2. **Env/container seed**: optional `MODELBENCH_ADMIN_EMAIL` + `MODELBENCH_ADMIN_PASSWORD` (min 12 chars) creates the first admin idempotently on app startup/migrate only when no users exist. Password is never logged.
3. **CLI**: `python -m modelbench.cli create-user --email ... --name ... --role admin --password-stdin` for operators and automation.

## Audit and config

- `record_audit` call sites take the actor from the request principal (`email` for users, key name for API keys, `service-token` for the shared token, `local-dev` in off mode). Auth events (setup, login success/failure, logout, password change, user create/update, role change, session revoke) are audited.
- New settings: `auth_mode` (`off`/`local`), `session_idle_hours`, `session_absolute_days`, `cookie_secure`, `bootstrap_admin_email`, `bootstrap_admin_password`. Env examples, Compose env passthrough, and `docs/operations/production-deployment.md` updated.

## Frontend design

- **Route structure**: move the 17 app screens under `src/app/(app)/` with `AppShell` in that route group's layout; `src/app/login/page.tsx` is standalone (no sidebar). URL paths are unchanged.
- **Auth provider** (`src/features/auth/`): calls `/api/v1/auth/status` and `/api/v1/auth/me`, exposes `user`, `permissions`, `can(permission)`, `login`, `logout`, `refresh`. In local mode, `401` from any API call redirects to `/login`; in `off` mode it never redirects.
- **Proxy route** (`frontend/src/app/api/v1/[...path]/route.ts`): stops injecting the shared bearer token. It forwards `Cookie`, `Authorization`, `X-API-Key`, and `Origin` headers untouched and forwards `Set-Cookie` from backend responses so the session cookie is set on the frontend origin. Health/ready remain public; all other routes rely on the caller's session/key.
- **Login page**: single card with email/password, generic error, first-run setup mode, and a note when `auth_mode` is `off`.
- **App shell**: topbar shows signed-in user name/role and a Sign out action. Sidebar/route visibility and mutation buttons are gated by `can(...)`: only admins see Settings/API keys; mutation buttons are disabled with a tooltip "Requires <permission>" when lacking permission. Backend remains the source of truth.
- **Settings → Roles**: rename to **Users & Roles** (admin-only). Shows the four role cards with real member counts, a users table (name, email, role, status, last login, actions: change role, reset password, revoke sessions, deactivate), and a "Add user" form.
- **Settings → API keys**: create form gains a role/scope select (default `viewer`); table shows scope and marks legacy-migrated keys.
- **Topbar**: fetch workspace name from `/workspace/summary` so non-admin roles don't need `settings:read`.

## Verification

- Backend: unit tests for Argon2 hashing/verification, password policy, permission matrix, session issue/expiry/revocation, CSRF origin rule, API key scope resolution and legacy migration; API tests for setup (once), login/logout/me, wrong password, inactive user, role change revoking sessions, last-admin guard, admin-only user management; route permission sweep test (401 anonymous, 403 wrong role, 200/201 allowed role across every router); audit actor assertion; existing 126 tests still pass.
- Frontend: `tsc --noEmit`, `npm run build`; live smoke: first-run setup enters app, login, session persists, sign out, viewer cannot see Settings or mutate, admin manages users, API key role enforcement, unauthenticated API call returns 401, dev `off` mode still opens app without login.
- Migration: `alembic upgrade head` on a fresh database and on an existing database (scope rewrite verified); downgrade drops only new tables.
- Compose config validation and production startup check (`auth_mode=off` rejected).

## Non-goals (v1)

- OIDC/SSO, SAML, or reverse-proxy identity headers (can layer on later via the same `Principal` abstraction).
- MFA/TOTP, email invites/password-reset emails, self-service signup, multi-workspace/tenant isolation, custom role editing.
- Per-user data ownership/row-level filtering: all active users share the single workspace, separated by role permissions.
