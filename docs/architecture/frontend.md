# Frontend Architecture

## Status

Phase 0 — Frontend Foundation is implemented:

- Approved design tokens configured through Tailwind CSS 4 CSS-first `@theme`.
- Shared responsive application shell (sidebar, top bar, workspace/notifications/
  account popovers, mobile navigation drawer, skip link).
- Reusable UI component library under `src/components/ui/`.
- All 17 canonical product routes render the shared shell and are wired to the
  backend API through `src/lib/api.ts`. `/` is the public landing page.
- Public authentication flows live outside the app shell: `/login`
  (`?request=1` opens the request-access form), `/request-access`,
  `/setup-password?token=...`, and `/forgot-password`. The request-access
  screens include a **View demo** entry that opens a read-only `viewer` session;
  the app shell then renders a persistent **Demo view · Read-only** banner.
  Admin account review lives at `/access-requests` under the authenticated app
  shell and is gated by the `access_requests:read` permission.
- Custom loading, error, and not-found states; metadata and favicon.

All API data comes from the live backend; demo seeding is explicit and no
fabricated records are shown in product views.

## Stack

| Concern | Choice |
| --- | --- |
| Framework | Next.js 16 (App Router, Turbopack) |
| Language | TypeScript (strict) |
| Styling | Tailwind CSS 4 (PostCSS plugin, CSS-first `@theme` tokens) |
| Fonts | `next/font/google`: Poppins, Lato, Source Code Pro |
| Runtime | Node.js 20.9+ |
| Package manager | npm with committed `package-lock.json` |

## Directory structure

```text
frontend/
├── src/
│   ├── app/                 # Routing, layouts, global styles, app states
│   │   ├── layout.tsx       # Fonts, metadata, ToastProvider, AppShell
│   │   ├── page.tsx         # Public landing page
│   │   ├── globals.css      # Tailwind 4 tokens and base styles
│   │   ├── loading.tsx
│   │   ├── error.tsx
│   │   ├── not-found.tsx
│   │   ├── icon.svg
│   │   └── <route>/page.tsx # 17 canonical routes
│   ├── components/
│   │   ├── ui/              # Primitive, reusable design-system components
│   │   ├── layout/          # Application shell, navigation, top bar
│   │   └── shared/          # Compositions reused across features
│   ├── lib/
│   │   ├── cn.ts            # Conditional className helper
│   │   └── navigation.ts    # Nav groups, routes, titles, helper functions
│   └── features/            # Feature-based modules (placeholders for now)
├── next.config.ts
├── postcss.config.mjs
├── tsconfig.json
├── package.json
└── package-lock.json
```

Feature directories contain placeholders only. When a feature is implemented it
owns its components, hooks, API calls, schemas and tests inside its directory.

## Design tokens

Tokens are declared in `src/app/globals.css` under `@theme inline`:

- **Color roles**: primary `#166534`, primary container `#14532D`, primary
  tint `#DCFCE7`, primary soft `#F0FDF4`, warm red `#DC5A4A`, error
  `#B91C1C`, warning `#D97706`, success `#15803D`, background/surface
  `#F5F6F4`, lowest surface `#FFFFFF`, on-surface `#252B28`, on-surface
  variant `#626C65`, outline variant `#E3E7E3`, plus supporting container
  and inverse roles.
- **Typography**: `display-lg`, `display-lg-mobile`, `headline-lg`,
  `headline-md`, `headline-sm`, `title-md`, `body-lg`, `body-md`, `body-sm`,
  `label-lg`, `label-md`, `label-sm`, `mono-md`, `mono-sm`.
- **Spacing**: `gutter-xs` (4px) through `gutter-xl` (24px), `section` (32px),
  `page-margin` (24px).
- **Radii**: `sm` 4px, `md` 8px, `lg` 12px, `full` 9999px (Tailwind default
  `rounded` = 6px for compact controls).
- **Motion**: `state-change` 120ms, `surface-enter` 200ms, `surface-exit`
  150ms, with the reference easings. Reduced-motion preferences collapse
  animations and transitions in base styles.

Reference screens live under `design/reference-screens/` and are not imported
into production code. The shell intentionally avoids claiming live backend
health: the sidebar footer shows the frontend version and `Shell ready`.

## UI component library

`src/components/ui/` exports domain-agnostic primitives through `index.ts`:
Button, Input, Select, Textarea, FormField, Badge, StatusIndicator, Card
(Header/Title/Description/Content/Footer), PageHeader, Tabs (List/Tab/Panel),
Dialog, Table (Head/Body/Row/HeaderCell/Cell), Skeleton, EmptyState,
ErrorState, Toast/ToastProvider/useToast, and Icon.

`src/components/layout/` contains `AppShell`, `Sidebar`/`SidebarPanel`,
`Topbar`, `MobileNavigation`, and `BrandMark`. Active navigation state,
breadcrumbs, mobile drawer focus trapping/Escape handling, and popover
dismissal are driven by `usePathname()` and `src/lib/navigation.ts`.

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
4. **Route metadata has one source.** Navigation labels, page titles,
   descriptions, icons, and planned scope are defined in `src/lib/navigation.ts`
   and consumed by both the shell and route pages.
5. **Server state has one owner.** When data fetching is introduced, API calls
   are typed and centralized rather than scattered across presentational
   components.
6. **API boundaries stay explicit.** Backend contracts are defined with
   TypeScript types mirroring Pydantic schemas; backend endpoints live under
   `/api/v1`.
7. **Design references are separate.** Assets and screen references live under
   `design/`, never inside `frontend/` production code.
8. **No premature abstractions.** Shared utilities are introduced when a second
   consumer exists. No state library, data-fetching layer, or component library
   is added before a feature requires it.

## Related documents

- [`backend.md`](backend.md) — backend architecture and API surface
- [`../../frontend/README.md`](../../frontend/README.md) — frontend commands and routes
- [`../../design/README.md`](../../design/README.md) — design reference layout
