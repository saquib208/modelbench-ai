# ModelBench AI — Frontend

Next.js (App Router), TypeScript and Tailwind CSS foundation for **ModelBench AI**.
The product and technical specification lives at [`../spec.md`](../spec.md), and
the frontend architecture notes are in
[`../docs/architecture/frontend.md`](../docs/architecture/frontend.md).

The frontend is a foundation shell only. Product features and API integration
are implemented in later phases; no feature modules have been built yet.

## Prerequisites

- Node.js 20.9+
- npm (package-lock.json is the committed lockfile)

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
│   ├── app/                 # Next.js App Router (layout, pages, global styles)
│   ├── components/
│   │   ├── ui/              # Reusable primitives (buttons, inputs, dialogs)
│   │   ├── layout/          # Shell, navigation, page structure
│   │   └── shared/          # Cross-feature composites
│   └── features/            # Feature-based modules
│       ├── dashboard/
│       ├── models/
│       ├── applications/
│       ├── datasets/
│       ├── benchmarks/
│       ├── executions/
│       ├── comparisons/
│       ├── evaluators/
│       ├── rag-testing/
│       ├── agent-testing/
│       ├── security/
│       ├── performance/
│       ├── regression/
│       ├── human-review/
│       └── reports/
├── next.config.ts
├── postcss.config.mjs
├── tsconfig.json
├── package.json
└── package-lock.json
```

Feature directories contain placeholders only; each feature will own its
components, hooks, API clients and types when that phase begins. Shared UI
primitives belong under `src/components/`, not inside feature folders.
