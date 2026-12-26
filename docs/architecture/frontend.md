# Frontend Architecture

## Status

Phase 1 provides a foundation shell only: a minimal Next.js App Router
application configured with TypeScript and Tailwind CSS. No product features,
API clients, authentication, or state management have been implemented.

## Stack

| Concern | Choice |
| --- | --- |
| Framework | Next.js (App Router) |
| Language | TypeScript (strict) |
| Styling | Tailwind CSS (PostCSS plugin, CSS-first configuration) |
| Runtime | Node.js 20.9+ |
| Package manager | npm with committed `package-lock.json` |

## Directory structure

```text
frontend/
├── src/
│   ├── app/                 # Routing, layouts, global styles
│   ├── components/
│   │   ├── ui/              # Primitive, reusable design-system components
│   │   ├── layout/          # Application shell, navigation, page scaffolding
│   │   └── shared/          # Compositions reused across multiple features
│   └── features/            # Feature-based modules (vertical slices)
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

Feature directories contain placeholders only. When a feature is implemented it
owns its components, hooks, API calls, schemas and tests inside its directory.

## Architectural rules

1. **Feature-first organization.** Product UI lives under `src/features/<feature>/`.
   A feature does not import another feature's internals; shared behavior moves to
   `src/components/shared/` or a dedicated shared module.
2. **Reusable UI is generic.** `src/components/ui/` contains primitives with no
   domain knowledge (buttons, inputs, dialogs, tables). `src/components/layout/`
   holds shell and navigation. `src/components/shared/` holds domain-aware
   composites used by more than one feature.
3. **App Router stays thin.** Files under `src/app/` compose layouts and feature
   entry points; they do not contain business logic.
4. **Server state has one owner.** When data fetching is introduced, API calls
   are typed and centralized rather than scattered across presentational
   components.
5. **API boundaries stay explicit.** Backend contracts are defined with
   TypeScript types mirroring Pydantic schemas; backend endpoints live under
   `/api/v1`.
6. **Design references are separate.** Assets and screen references live under
   `design/`, never inside `frontend/` production code.
7. **No premature abstractions.** Shared utilities are introduced when a second
   consumer exists. No state library, data-fetching layer, or component library
   is added before a feature requires it.

## Related documents

- [`backend.md`](backend.md) — backend architecture and API surface
- [`../../frontend/README.md`](../../frontend/README.md) — frontend commands
- [`../../design/README.md`](../../design/README.md) — design reference layout
