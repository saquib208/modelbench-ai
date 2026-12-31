# Free Deployment Guide (Vercel + Render + Neon)

This guide deploys ModelBench AI end to end on free tiers:

| Piece | Service | Free tier notes |
|---|---|---|
| Frontend (Next.js) | [Vercel Hobby](https://vercel.com) | HTTPS + global CDN. Hobby is for personal/non-commercial use; use Pro or an alternative if this is a commercial site. |
| Backend (FastAPI + Docker) | [Render Free Web Service](https://render.com) | Sleeps after ~15 min idle; cold start can take ~50 s. 750 instance-hours/month. |
| PostgreSQL | [Neon Free](https://neon.tech) | Serverless Postgres with TLS and branching. Check current storage/compute limits. |

Total cost: **$0** with the free subdomains (`*.vercel.app`, `*.onrender.com`). A custom domain costs roughly $10–15/year.

> The repo already includes `render.yaml` (Render Blueprint), `backend/Dockerfile` (locked dependencies + auto-migrate on boot), and `frontend/next.config.ts` / the server proxy route. The frontend proxy keeps the Render URL and session cookies first-party and signs the real client IP to the backend.

## 0. Push the code to GitHub

Render and Vercel deploy from a Git remote. Create a GitHub repo and push this project (never commit `.env` files — only `.env.example`).

```bash
git add .
git commit -m "Add ModelBench AI platform"
git remote add origin git@github.com:<you>/modelbench-ai.git
git push -u origin main
```

CI runs backend lint/type/tests, frontend typecheck/build, compose config validation, and Docker image builds.

## 1. Create the Neon database

1. Create a Neon project in a region close to your Render region (the Blueprint defaults to `oregon`).
2. Copy the **direct** connection string (not the `-pooler` one), e.g.:
   `postgresql://neondb_owner:...@ep-xxxx.us-west-2.aws.neon.tech/neondb?sslmode=require`
3. ModelBench normalizes that to `postgresql+asyncpg://...?ssl=require`, so you can paste the Neon string as-is.
4. Keep the direct connection string: the backend runs as a single Render instance, and asyncpg works best without a transaction pooler in front. If you later switch to the pooled host, add `?statement_cache_size=0` and test migrations/login.

Migrations run automatically on backend boot (`alembic upgrade head` in `backend/Dockerfile`).

## 2. Deploy the backend on Render

1. Render Dashboard → **New → Blueprint** → select your GitHub repo.
2. Render reads `render.yaml` and creates the free `modelbench-api` Docker web service.
3. Fill the prompted environment variables:
   - `MODELBENCH_DATABASE_URL` — your Neon direct connection string.
   - `MODELBENCH_PUBLIC_APP_URL` — can be `https://placeholder.vercel.app` for now; update in step 4.
   - `MODELBENCH_CORS_ORIGINS` — can be `["https://placeholder.vercel.app"]` for now; update in step 4.
   - `MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL` — optional; reuse the QualityHub Slack webhook.
   - `MODELBENCH_RESEND_API_KEY` — optional; reuse the QualityHub Resend key. Copyable password-setting links still work if unset or email fails.
4. Render generates `MODELBENCH_API_AUTH_TOKEN` and `MODELBENCH_PROXY_SHARED_SECRET`. If a generated value is shorter than 32 characters, replace it with `openssl rand -hex 32`.
5. Wait for the deploy, then copy:
   - Backend URL: `https://modelbench-api-<suffix>.onrender.com`
   - `MODELBENCH_PROXY_SHARED_SECRET` value from Render → Environment.

Verify:

```bash
curl -fsS https://modelbench-api-<suffix>.onrender.com/api/v1/health
curl -fsS https://modelbench-api-<suffix>.onrender.com/api/v1/ready
```

The first request after idle may take ~50 s (Render free spin-up). `/api/v1/ready` returns 200 only when Neon is reachable and migrated.

## 3. Deploy the frontend on Vercel

1. Vercel Dashboard → **Add New → Project** → import the same GitHub repo.
2. Set **Root Directory** to `frontend`. Framework preset: Next.js. Build command `npm run build`, install `npm ci`.
3. Add Production environment variables:
   - `MODELBENCH_API_ORIGIN` = `https://modelbench-api-<suffix>.onrender.com`
   - `MODELBENCH_PROXY_SHARED_SECRET` = the exact value from Render
4. Deploy. Copy the production URL, e.g. `https://modelbench-<suffix>.vercel.app`.
5. The API route proxy allows up to 60 s (`maxDuration = 60`) so free-tier backend wake-ups can finish. If a request still times out during cold start, refresh once.

Do not add `MODELBENCH_API_AUTH_TOKEN` to Vercel — browsers authenticate with the `mb_session` cookie and the proxy shared secret only signs the client IP header.

## 4. Connect the two URLs

In Render → `modelbench-api` → Environment, update and save:

| Variable | Value |
|---|---|
| `MODELBENCH_PUBLIC_APP_URL` | `https://modelbench-<suffix>.vercel.app` |
| `MODELBENCH_CORS_ORIGINS` | `["https://modelbench-<suffix>.vercel.app"]` |

Render redeploys automatically. These two must match your final frontend origin exactly (scheme + host, no trailing slash). Otherwise signed-in create/edit requests are rejected with `403 csrf_origin_mismatch`, and approval/password-setup emails link to localhost.

If you add a custom domain later, update both values (and add any extra origins to the JSON array).

## 5. First-run admin and smoke test

1. Open `https://modelbench-<suffix>.vercel.app/login`. On a fresh database, create the first admin account (12+ character password).
2. Open `/access-requests`, submit a request from `/request-access`, and verify:
   - A pending request appears in the admin console.
   - Slack receives the notification (if configured).
   - Approving creates a local user and a one-time setup link; email sends if Resend is configured, and the copyable link is always shown.
3. Open the setup link in a private window, set a password, sign in, and confirm the role restrictions.
4. Check `/api/v1/auth/status` through the frontend origin:
   `https://modelbench-<suffix>.vercel.app/api/v1/auth/status`

## 6. Demo-view decision

Leave `MODELBENCH_DEMO_VIEWER_PASSWORD` **unset** on a private production workspace. The public "View demo" button is hidden/unavailable when it is unset.

The `viewer` role can read the entire workspace, so public demos are only safe against sample data. If you want a public demo, use a separate Neon branch/database and a separate Render service (or a sample-only workspace) with a 12+ char demo password — never point demo access at real customer data.

## 7. Stay free and reliable

- **Cold starts:** Render Free sleeps after ~15 min idle. Optionally create a free [UptimeRobot](https://uptimerobot.com) HTTP monitor every 5 minutes for `https://modelbench-api-<suffix>.onrender.com/api/v1/health` (and the frontend `/`). That keeps the service warm; one always-on free service is roughly 744 h/month against Render's 750 h allowance. If you prefer to preserve hours, accept the ~50 s first-request wake-up instead.
- **Do not use Render Free Postgres** for production: it expires after 30 days. Neon Free is persistent (subject to its own inactivity/compute limits).
- **Keep one backend instance:** rate limiting and login throttling are in-process. The Blueprint uses one free instance; don't scale to multiple instances without moving rate limits to a proxy/WAF.
- **Logs/monitoring:** Render logs (free), Resend delivery logs, Slack notifications. Add Better Stack/UptimeRobot free alerts for `/api/v1/ready` and `/`.
- **Backups:** Neon provides restore/branching on its free plan (check the current restore window). Also take periodic logical backups:
  ```bash
  pg_dump --format=custom --no-owner --file modelbench-$(date +%F).dump "$NEON_DATABASE_URL"
  pg_restore --clean --if-exists --no-owner --dbname "$STAGING_DATABASE_URL" modelbench-$(date +%F).dump
  ```
  You can run this from a scheduled GitHub Actions workflow and upload the dump as a private artifact, or keep it locally. Test a restore periodically.
- **Free staging/demo:** create a Neon branch (copy-on-write) for a staging or demo database; point a second Render service or local backend at it.
- **Secrets:** keep Render/Vercel env vars private; rotate `MODELBENCH_API_AUTH_TOKEN` and `MODELBENCH_PROXY_SHARED_SECRET` if exposed (update both services together). Never commit `.env`.
- **Resend free tier:** ~3,000 emails/month, 100/day. Verify the `olivecv.com` sender domain (or change `MODELBENCH_ACCESS_REQUEST_FROM_EMAIL` to your verified sender).
- **Vercel preview deployments:** preview URLs differ from production, so auth mutations from preview hosts fail CSRF until you add the preview origin to `MODELBENCH_CORS_ORIGINS`. Use the production URL for auth testing, or add a stable preview domain.
- **Security headers:** Next.js serves CSP and HSTS in production; Vercel/Render terminate TLS. Review the CSP `'unsafe-inline'` allowance if you add stricter nonce-based CSP later.

## 8. Free alternatives and ideas

| Option | Good for | Trade-offs |
|---|---|---|
| **Vercel Hobby + Render Free + Neon Free** (recommended) | Fastest zero-cost launch | Vercel Hobby is non-commercial; Render sleeps; ~50 s cold start |
| **Netlify Free + Render Free + Neon Free** | Commercial-friendly free frontend if Vercel Hobby terms don't fit | Next.js runtime quirks; check function timeout vs Render cold start |
| **Cloudflare Pages + Neon** | Global CDN, commercial-friendly free tier | Next.js needs OpenNext adapter and more setup; proxy/route handler changes |
| **Oracle Cloud Always Free VM** | Always-on single-tenant stack with Docker Compose + Caddy TLS | Requires a credit card and Linux ops; manually manage updates/backups |
| **Supabase Free Postgres** | Dashboard + auth extras | Database pauses after inactivity; 500 MB limit; keep Neon if you just need Postgres |
| **Cloudflare free DNS/WAF in front of a custom domain** | DDoS protection, basic analytics, custom domain | Optional; configure origin TLS and pass real client IP carefully |
| **Resend + Slack free tiers** | Access-request email + admin alerts | Email sender domain must be verified; copyable link fallback always works |
| **UptimeRobot / Better Stack Free** | Uptime alerts + keep-warm ping | Free plan limits; ignore expected sleep if you choose not to warm |

### When to stop using free tiers

Move to paid managed hosting when you need: always-on latency, multiple backend instances, SSO/multi-tenancy, guaranteed backups/SLA, or commercial Vercel terms. The application is already containerized and CI-verified, so migrating from Render/Neon to a paid host is mostly env-var changes.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Frontend shows `upstream_unavailable` / 502/504 | Backend is waking from sleep or failed to start. Open the Render logs; check `/api/v1/ready` and env vars. |
| `403 csrf_origin_mismatch` on login/create | `MODELBENCH_CORS_ORIGINS` must include the exact frontend origin (`https://...`). |
| Login succeeds but cookie not kept | Ensure you use HTTPS and `MODELBENCH_COOKIE_SECURE=true`; use the frontend domain, not the Render backend URL, in the browser. |
| Database SSL / driver error | Paste the Neon URL with `?sslmode=require`; ModelBench converts it to asyncpg + `ssl=require`. Prefer the direct (non-`-pooler`) host. |
| Emails link to `localhost` | Set `MODELBENCH_PUBLIC_APP_URL` to the production frontend URL. |
| Rate limit blocks everyone | `MODELBENCH_PROXY_SHARED_SECRET` must match on Render and Vercel; otherwise the backend sees only the Vercel function IP. |
| Backend container exits at startup | Check that `MODELBENCH_API_AUTH_TOKEN` and `MODELBENCH_PROXY_SHARED_SECRET` are real 32+ char secrets, not placeholders; production validation rejects them. |
