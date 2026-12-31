# ModelBench AI — Frontend

Next.js (App Router), TypeScript and Tailwind CSS 4 frontend for **ModelBench AI**.
The product and technical specification lives at [`../spec.md`](../spec.md), and
the frontend architecture notes are in
[`../docs/architecture/frontend.md`](../docs/architecture/frontend.md).

## Implemented product

All 17 product screens are wired to the backend API through a typed client in
`src/lib/api.ts`:

- **Workspace**: Overview dashboard with persisted KPIs, trend charts and activity.
- **Testing**: Models registry, external Applications, versioned Datasets with
  test-case editing, Test Suites, Benchmark Studio, Executions, and Comparisons.
- **Evaluation**: Evaluators with configuration/preview, RAG Testing, Agent
  Testing, Security & Red Team triage/retest, and Performance & Cost analytics.
- **Quality Management**: Regression & Release Gates, Human Review
  adjudication with calibration export, and the Reports library with
  JSON/CSV/Markdown/PDF exports.
- **Administration**: Workspace Settings with general/execution/notification
  configuration, provider credentials, roles, API keys, and audit logs, plus
  Access Requests for reviewing account requests, approving accounts, rejecting
  requests, and copying/resending one-time password-setting links.
- **Authentication & onboarding**: local sign-in (`/login`), first-run setup,
  public request-access form (`/login?request=1` or `/request-access`) with a
  **View demo** read-only demo entry, one-time password setup
  (`/setup-password?token=...`), forgot-password guidance, and account-menu
  password change/sign out. Demo sessions display a persistent
  “Demo view · Read-only” banner and disabled workspace mutations.

Shared shell behaviour:

- The sidebar footer shows the API version from `/api/v1/ready` and a live
  backend readiness indicator.
- The top bar reads the workspace name from settings, provides working global
  search across models, applications, datasets, suites, experiments and reports,
  and shows real alerts (pending reviews, failed gates, open security findings).
- The account menu shows the signed-in local user, role, and workspace, and
  provides password change and sign-out actions.

## Design foundation

- **Design tokens** in `src/app/globals.css` using Tailwind CSS 4 CSS-first
  `@theme` configuration. No purple/violet/indigo colors are used.
- **Typography** via `next/font/google` in `src/app/layout.tsx`: Poppins for
  headings, Lato for body/labels, and Source Code Pro for code/technical
  identifiers.
- **Reusable UI primitives** (`src/components/ui/`): Button, Input, Select,
  Textarea, Badge, StatusIndicator, Card, PageHeader, Tabs, Dialog, Table,
  Skeleton, EmptyState, ErrorState, Toast, FormField, and Icon.
- **App states**: custom `not-found.tsx`, route `error.tsx` boundary, and
  `loading.tsx` skeleton.
- **Metadata and icon**: title template `%s — ModelBench AI`, application
  metadata, viewport theme color, and `src/app/icon.svg` favicon.

## Prerequisites

- Node.js 20.9+
- npm (`package-lock.json` is the committed lockfile)
- Running backend API (the Next.js server route `src/app/api/v1/[...path]/route.ts`
  proxies `/api/v1/*` to `MODELBENCH_API_ORIGIN`, defaulting to
  `http://127.0.0.1:8000`, forwards session cookies/`Set-Cookie`, and signs the
  client IP with `MODELBENCH_PROXY_SHARED_SECRET`; override the browser base
  path with `NEXT_PUBLIC_API_BASE`)

## Free deployment (Vercel)

Deploy with Root Directory `frontend` and Production env vars:

- `MODELBENCH_API_ORIGIN` — Render backend URL, e.g. `https://modelbench-api-xxxx.onrender.com`
- `MODELBENCH_PROXY_SHARED_SECRET` — same 32+ char secret as the backend

The proxy route allows up to 60 s for Render free-tier cold starts. See
[`../docs/operations/free-deployment.md`](../docs/operations/free-deployment.md)
for the complete Vercel + Render + Neon guide.

## Commands

Run from `frontend/`:

```bash
npm install
npm run dev        # http://localhost:3000
npm run build
npm run start
npm run typecheck
```

## Source layout

```text
frontend/
├── src/
│   ├── app/                 # Next.js App Router (17 canonical routes)
│   │   ├── layout.tsx       # Fonts, metadata, ToastProvider, AppShell
│   │   ├── page.tsx         # Public landing page
│   │   ├── globals.css      # Tailwind 4 @theme tokens and base styles
│   │   ├── loading.tsx      # Route loading skeleton
│   │   ├── error.tsx        # Route error boundary
│   │   ├── not-found.tsx    # Custom 404 page
│   │   ├── icon.svg         # Custom favicon
│   │   └── <route>/page.tsx # Canonical route pages
│   ├── components/
│   │   ├── ui/              # Reusable, domain-agnostic primitives
│   │   └── layout/          # Shell, sidebar, topbar, mobile navigation
│   ├── lib/
│   │   ├── api.ts           # Typed backend API client
│   │   ├── types.ts         # Shared response types
│   │   ├── format.ts        # Number/percent/currency/date formatters
│   │   ├── use-api.ts       # Loading/error/reload data hook
│   │   ├── cn.ts            # Conditional className helper
│   │   └── navigation.ts    # Route metadata and active-route helpers
│   └── features/            # Feature screens (one per product route)
├── next.config.ts
├── postcss.config.mjs
├── tsconfig.json
├── package.json
└── package-lock.json
```

## Canonical routes

| Group | Path | Page title | Navigation label |
| --- | --- | --- | --- |
| Public | `/` | AI quality engineering workspace | — |
| Auth | `/login` | Sign in | — |
| Auth | `/login?request=1` | Sign in + request access | — |
| Public | `/request-access` | Request access | — |
| Auth | `/setup-password` | Set your password | — |
| Auth | `/forgot-password` | Reset your password | — |
| Workspace | `/overview` | Overview | Overview |
| Testing | `/models` | Models Registry | Models |
| Testing | `/applications` | Applications | Applications |
| Testing | `/datasets` | Datasets | Datasets |
| Testing | `/test-suites` | Test Suites | Test Suites |
| Testing | `/benchmark-studio` | Benchmark Studio | Benchmark Studio |
| Testing | `/executions` | Execution Details | Executions |
| Testing | `/comparisons` | Model & App Comparisons | Comparisons |
| Evaluation | `/evaluators` | Evaluators | Evaluators |
| Evaluation | `/rag-testing` | RAG Evaluation | RAG Testing |
| Evaluation | `/agent-testing` | Agent Testing | Agent Testing |
| Evaluation | `/security-red-team` | Security & Red Team | Security & Red Team |
| Evaluation | `/performance-cost` | Performance & Cost | Performance & Cost |
| Quality Management | `/regression-gates` | Regression & Release Gates | Regression & Release Gates |
| Quality Management | `/human-review` | Human Review Queue | Human Review |
| Quality Management | `/reports` | Reports Library | Reports |
| Administration | `/access-requests` | Access Requests | Access Requests |
| Administration | `/settings` | Workspace Settings | Settings |

Route definitions, titles, descriptions, icons, and navigation groups live in
`src/lib/navigation.ts`, the single source of truth for navigation and route
metadata.
