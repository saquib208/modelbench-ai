# Production Deployment

This document describes the minimum production setup for ModelBench AI.
For a zero-cost single-tenant deployment, see the [Free Deployment Guide](free-deployment.md) (Vercel + Render + Neon, using the checked-in `render.yaml`).

## Readiness model

ModelBench is production-deployable as a **single-tenant internal platform** with built-in local users, server-side sessions, and role-based access control (RBAC). Before internet-facing or multi-tenant use, add SSO/enterprise identity federation, managed secrets, TLS termination, backups, monitoring, and a reviewed data-retention policy.

## Required controls

- **Authentication**: production forces `MODELBENCH_AUTH_MODE=local`. Users sign in with email/password (Argon2id hashes, 12+ character passwords) and receive an `HttpOnly`, `SameSite=Lax` session cookie (`mb_session`, `Secure` in production). Set `MODELBENCH_COOKIE_SECURE=true` and terminate TLS in front of the app.
- **Service token**: set `MODELBENCH_API_AUTH_TOKEN` to a random secret of at least 32 chars (`openssl rand -hex 32`). Production startup fails if it is missing or looks like a placeholder. Automation and external API clients send `Authorization: Bearer <token>` (admin-equivalent) or a stored workspace API key (`Authorization: Bearer mbk_...` / `X-API-Key`). Browsers do **not** use the shared token; the Next.js proxy forwards session cookies.
- **First-run setup**: on first boot with an empty users table, open `https://<domain>/login` and create the initial admin account. Alternatively set `MODELBENCH_ADMIN_EMAIL` and `MODELBENCH_ADMIN_PASSWORD` (12+ chars) before first start; the seed runs only when no users exist and is idempotent.
- **Network**: publish only behind HTTPS reverse proxy/load balancer. The provided Docker Compose binds ports to `127.0.0.1` by default.
- **Database**: use managed PostgreSQL with backups and encryption at rest. Run migrations before serving traffic (`alembic upgrade head`; compose does this via the `migrate` service). Migration `0004_local_auth` creates `users`/`user_sessions` and rewrites legacy API key scopes.
- **Secrets**: store DB/password/provider keys in a secret manager or root-only env file. Never commit `.env`. Passwords, session tokens and raw API keys are never logged.
- **CORS**: set `MODELBENCH_CORS_ORIGINS` to explicit HTTPS origins. Session-cookie mutations require a matching `Origin` header (CSRF protection); browser calls must originate from the configured origin.
- **Docs**: API docs are always disabled when `MODELBENCH_ENVIRONMENT=production`.
- **Provider egress**: keep `MODELBENCH_ALLOW_PRIVATE_ENDPOINTS=false`; set `MODELBENCH_ALLOWED_ENDPOINT_HOSTS` when you want an allowlist.
- **Rate limiting**: production enables an in-memory per-client limit (`MODELBENCH_RATE_LIMIT_PER_MINUTE`, default 120) plus failed-login throttling (10 failures per email/IP per minute). For multi-instance deployments enforce limits at the reverse proxy/WAF instead.

## Docker Compose (baseline)

```bash
cp .env.example .env
# Edit .env: set strong POSTGRES_PASSWORD and a real 64-char MODELBENCH_API_AUTH_TOKEN
# Keep MODELBENCH_COOKIE_SECURE=true behind HTTPS.
# e.g. openssl rand -hex 32
docker compose up -d --build
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS http://127.0.0.1:8000/api/v1/ready
```

Services: `postgres` (healthchecked), `migrate` (one-shot Alembic upgrade), `backend` (uvicorn, non-root), `frontend` (Next.js standalone, non-root).

Then open `https://<domain>/login` to complete first-run admin setup, or rely on the optional bootstrap admin env vars.

## Environment variables

See `backend/.env.example` and `.env.example`. Key production settings:

| Variable | Purpose |
|---|---|
| `MODELBENCH_ENVIRONMENT` | `production` |
| `MODELBENCH_DATABASE_URL` | PostgreSQL DSN |
| `MODELBENCH_API_AUTH_TOKEN` | Required in production; shared service/automation token (admin) |
| `MODELBENCH_PROXY_SHARED_SECRET` | 32+ char secret shared with the Next.js proxy so rate limits/login throttling/session audit fields use the verified client IP (not the proxy IP) |
| `MODELBENCH_AUTH_MODE` | `local` in production (forced; `off` is rejected). Dev/test default is `off` |
| `MODELBENCH_REQUIRE_AUTH` | Fail closed when auth is misconfigured |
| `MODELBENCH_SESSION_IDLE_HOURS` | Session idle timeout (default 12, max 168) |
| `MODELBENCH_SESSION_ABSOLUTE_DAYS` | Session absolute lifetime (default 7, max 90) |
| `MODELBENCH_COOKIE_SECURE` | `true` in production; requires HTTPS |
| `MODELBENCH_ADMIN_EMAIL` | Optional bootstrap admin email (used only when users table is empty) |
| `MODELBENCH_ADMIN_PASSWORD` | Optional bootstrap admin password (12+ chars, set with email) |
| `MODELBENCH_DEMO_VIEWER_EMAIL` | Optional read-only demo account email (`DEMO_VIEWER_EMAIL` alias; default `demo-viewer@modelbench.local`) |
| `MODELBENCH_DEMO_VIEWER_PASSWORD` | Opt-in 12+ char password enabling the public “View demo” read-only view (`DEMO_VIEWER_PASSWORD` alias); unset disables demo access |
| `MODELBENCH_PUBLIC_APP_URL` | Public frontend URL used in access-request and password-setting emails/links |
| `MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL` | Slack webhook for new access requests; can reuse the same channel as QualityHub (`SLACK_ACCESS_REQUEST_WEBHOOK_URL` alias) |
| `MODELBENCH_RESEND_API_KEY` | Optional Resend key for approval/reset emails; copyable links remain on failure (`RESEND_API_KEY` alias) |
| `MODELBENCH_ACCESS_REQUEST_FROM_EMAIL` | Verified Resend sender, e.g. `ModelBench AI <noreply@example.com>` (`DEFAULT_FROM_EMAIL` alias) |
| `MODELBENCH_PASSWORD_RESET_EXPIRY_HOURS` | One-time password-setting link lifetime (default 24) |
| `MODELBENCH_EXPOSE_DOCS` | Keep `false` in production unless protected |
| `MODELBENCH_CORS_ORIGINS` | Explicit allowed origins JSON array |
| `MODELBENCH_ALLOWED_ENDPOINT_HOSTS` | Optional outbound model endpoint allowlist |
| `MODELBENCH_ALLOW_PRIVATE_ENDPOINTS` | Keep `false` unless intentionally needed |
| `MODELBENCH_LOG_JSON` | `true` for log pipelines |

## Users, roles and permissions

Roles are fixed in code:

| Role | Summary |
|---|---|
| `admin` | Full access (`*`), including Settings, API keys, users and audit logs |
| `qa_engineer` | Read all testing surfaces; create/edit models, applications, datasets, suites, experiments, reviews, reports |
| `security_reviewer` | Read all testing surfaces; write datasets, reviews, security findings, red-team pack imports, release gates, reports |
| `viewer` | Read-only across testing surfaces; no Settings/API keys/users/audit access |

Workspace settings, access requests, API keys, user management and audit logs are admin-only. Users manage their own password at `/login` → account flow (`POST /api/v1/auth/password`), which revokes other sessions. Changing a user's role or deactivating them revokes their sessions; at least one active admin must remain.

Public request-access flow: `/login?request=1` (or `/request-access`) submits a pending request, notifies the configured Slack webhook, and creates no account. Admins review requests at `/access-requests`, where approve provisions a local user with the requested role and a 24-hour single-use `/setup-password?token=...` link. Approval/resend emails use Resend when configured and the admin console always shows a copyable link fallback. The requester consumes the link, sets a password (12+ chars), and signs in normally.

Read-only demo view: when `MODELBENCH_DEMO_VIEWER_PASSWORD` is configured, the request-access screens show **View demo**, which calls the public `POST /api/v1/auth/demo` endpoint and opens a `viewer` session for the dedicated demo account. The workspace shows a persistent “Demo view · Read-only” banner, hides or disables create/edit/delete actions, blocks password changes, and offers **Request full access** / **Exit demo**. `viewer` permissions cover the whole workspace, so only enable demo access against sample/demo data; the demo account is seeded only after the first admin exists and is refused if its role is not `viewer`.

API keys are created with a role scope (`viewer` default, `qa_engineer`, `security_reviewer`, `admin`). Legacy key scopes are migrated safely: `Workspace` → `admin`, `CI/CD` → `qa_engineer`, `Read Only` → `viewer`, flagged with a `Legacy full access` badge.

Operators can also create users from the backend container:

```bash
docker compose exec backend python -m modelbench.cli create-user \
  --email qa@example.com --name "QA User" --role qa_engineer --password-stdin
```

## Verification

```bash
# Service token / automation call
curl -fsS -H "Authorization: Bearer $MODELBENCH_API_AUTH_TOKEN" \
  http://127.0.0.1:8000/api/v1/models

# Browser session login flow
curl -fsS -c cookies.txt -H "Content-Type: application/json" \
  -H "Origin: https://<domain>" \
  -d '{"email":"admin@example.com","password":"<password>"}' \
  https://<domain>/api/v1/auth/login
curl -fsS -b cookies.txt https://<domain>/api/v1/auth/me
```

## Backups and restore

- Back up PostgreSQL before deploys and on schedule: `pg_dump --format=custom --file modelbench.dump "$MODELBENCH_DATABASE_URL_SYNC_OR_PG_DSN"`.
- Restore to a staging DB first: `pg_restore --clean --if-exists --dbname ... modelbench.dump`.
- Keep uploaded/imported artifacts and `.env` secrets in your backup policy. The database now contains password hashes and session records; protect backups accordingly.

## Rollback

1. Stop traffic / scale down backend.
2. Restore previous app image tag.
3. Restore DB backup if the migration is destructive (prefer forward-fix migrations).
4. Run `alembic upgrade head` only when schema matches the app version.
5. Verify `/api/v1/ready` before reopening traffic.

Downgrading migration `0005_access_requests` drops `access_requests` and `password_reset_tokens`; downgrading `0004_local_auth` drops `users` and `user_sessions`. Export any needed local account data first.

## Health checks

- Liveness: `GET /api/v1/health` (process up).
- Readiness: `GET /api/v1/ready` (DB `SELECT 1`).
- Auth status: `GET /api/v1/auth/status` (public; reports `setup_required` and `auth_mode`).

## Known limitations

- No SSO/enterprise identity federation or multi-tenant isolation; local users and RBAC cover single-tenant workspaces.
- In-memory rate limiting and login throttling are per-process; enforce limits at reverse proxy/WAF for multi-instance deployments.
- `MODELBENCH_PROXY_SHARED_SECRET` must be configured when the Next.js proxy is the only caller; without it, all browser traffic shares the proxy IP for rate limiting and session audit fields.
- Background work runs in-process; use a dedicated worker/queue for heavy hosted workloads.
- Reports and evaluation payloads may contain prompts/responses; configure retention and access controls appropriately.
- Docker builds use the workspace lockfile (`uv.lock` / `package-lock.json`) and CI builds both images; rebuild and redeploy after dependency updates.
