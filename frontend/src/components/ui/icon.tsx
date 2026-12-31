import type { ComponentProps, ReactNode } from "react";

import { cn } from "@/lib/cn";

export type IconName =
  | "dashboard"
  | "hub"
  | "api"
  | "database"
  | "checklist"
  | "tune"
  | "play-circle"
  | "compare"
  | "rule"
  | "search"
  | "account-tree"
  | "shield"
  | "speed"
  | "verified"
  | "rate-review"
  | "assessment"
  | "settings"
  | "menu"
  | "close"
  | "bell"
  | "unfold-more"
  | "chevron-down"
  | "alert-triangle"
  | "alert-circle"
  | "info"
  | "check-circle"
  | "check"
  | "inbox"
  | "layers"
  | "clock"
  | "plus"
  | "arrow-right"
  | "copy"
  | "mail"
  | "key";

const icons: Record<IconName, ReactNode> = {
  dashboard: (
    <>
      <rect x="3" y="3" width="7.5" height="7.5" rx="1.5" />
      <rect x="13.5" y="3" width="7.5" height="7.5" rx="1.5" />
      <rect x="3" y="13.5" width="7.5" height="7.5" rx="1.5" />
      <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.5" />
    </>
  ),
  hub: (
    <>
      <circle cx="12" cy="12" r="2.25" />
      <circle cx="5" cy="5" r="1.75" />
      <circle cx="19" cy="5" r="1.75" />
      <circle cx="5" cy="19" r="1.75" />
      <circle cx="19" cy="19" r="1.75" />
      <path d="m6.4 6.4 3.9 3.9M17.6 6.4l-3.9 3.9M6.4 17.6l3.9-3.9M17.6 17.6l-3.9-3.9" />
    </>
  ),
  api: (
    <>
      <rect x="4" y="4" width="6" height="6" rx="1.5" />
      <rect x="14" y="4" width="6" height="6" rx="1.5" />
      <rect x="4" y="14" width="6" height="6" rx="1.5" />
      <rect x="14" y="14" width="6" height="6" rx="1.5" />
      <path d="M10 7h4M7 10v4M17 10v4M10 17h4" />
    </>
  ),
  database: (
    <>
      <ellipse cx="12" cy="5.5" rx="7.5" ry="3" />
      <path d="M4.5 5.5v6c0 1.66 3.36 3 7.5 3s7.5-1.34 7.5-3v-6" />
      <path d="M4.5 11.5v6c0 1.66 3.36 3 7.5 3s7.5-1.34 7.5-3v-6" />
    </>
  ),
  checklist: (
    <>
      <path d="M4 6.5 5.5 8 8 5M4 12l1.5 1.5L8 10.5M4 17.5 5.5 19 8 16.5" />
      <path d="M11 6.5h9M11 12h9M11 17.5h9" />
    </>
  ),
  tune: (
    <>
      <path d="M4 6h8M16 6h4M4 12h4M12 12h8M4 18h10M18 18h2" />
      <circle cx="14" cy="6" r="2" />
      <circle cx="10" cy="12" r="2" />
      <circle cx="16" cy="18" r="2" />
    </>
  ),
  "play-circle": (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m10 8.25 5.5 3.75-5.5 3.75Z" />
    </>
  ),
  compare: (
    <>
      <path d="m7 4-4 4 4 4M3 8h18M17 12l4 4-4 4M21 16H3" />
    </>
  ),
  rule: (
    <>
      <path d="M10 6h10M10 12h10M10 18h10" />
      <path d="m3.5 6 1.5 1.5L7.5 5M3.5 12l1.5 1.5L7.5 11M3.5 18l1.5 1.5L7.5 17" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4.5 4.5" />
    </>
  ),
  "account-tree": (
    <>
      <rect x="9" y="3" width="6" height="4" rx="1" />
      <rect x="3" y="17" width="6" height="4" rx="1" />
      <rect x="15" y="17" width="6" height="4" rx="1" />
      <path d="M12 7v4M6 17v-3h12v3M12 11v3" />
    </>
  ),
  shield: (
    <>
      <path d="M12 3 5 6v5c0 4.4 2.9 7.8 7 10 4.1-2.2 7-5.6 7-10V6l-7-3Z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
  speed: (
    <>
      <path d="M5.5 18a9 9 0 1 1 13 0" />
      <path d="m12 14 4-5" />
      <circle cx="12" cy="14" r="1.25" fill="currentColor" stroke="none" />
    </>
  ),
  verified: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m8.25 12 2.5 2.5 5-5" />
    </>
  ),
  "rate-review": (
    <>
      <path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H9l-5 4V6Z" />
      <path d="M8 9h8M8 12h5" />
    </>
  ),
  assessment: (
    <>
      <rect x="4" y="4" width="16" height="16" rx="2" />
      <path d="M8 16v-4M12 16V8M16 16v-6" />
    </>
  ),
  settings: (
    <>
      <circle cx="12" cy="12" r="3.25" />
      <path d="M12 2.75v2.5M12 18.75v2.5M2.75 12h2.5M18.75 12h2.5M5.46 5.46l1.77 1.77M16.77 16.77l1.77 1.77M18.54 5.46l-1.77 1.77M7.23 16.77l-1.77 1.77" />
      <circle cx="12" cy="12" r="6.5" />
    </>
  ),
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  bell: (
    <>
      <path d="M18 8a6 6 0 0 0-12 0c0 6-2.5 6-2.5 8h17C20.5 14 18 14 18 8Z" />
      <path d="M10 20a2.2 2.2 0 0 0 4 0" />
    </>
  ),
  "unfold-more": <path d="m7 9 5-5 5 5M7 15l5 5 5-5" />,
  "chevron-down": <path d="m6 9 6 6 6-6" />,
  "alert-triangle": (
    <>
      <path d="M10.3 4.3 2.9 17a2 2 0 0 0 1.7 3h14.8a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0Z" />
      <path d="M12 9v4M12 17h.01" />
    </>
  ),
  "alert-circle": (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 8v5M12 16.5h.01" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5M12 7.5h.01" />
    </>
  ),
  "check-circle": (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="m8.25 12 2.5 2.5 5-5" />
    </>
  ),
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  inbox: (
    <>
      <path d="M4 5h16v14H4z" />
      <path d="M4 13h4l2 3h4l2-3h4" />
    </>
  ),
  layers: (
    <>
      <path d="m12 3 9 5-9 5-9-5 9-5Z" />
      <path d="m3 12 9 5 9-5M3 16l9 5 9-5" />
    </>
  ),
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  "arrow-right": <path d="M4 12h16m-6-6 6 6-6 6" />,
  copy: (
    <>
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1" />
    </>
  ),
  mail: (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3.5 7 8.5 6 8.5-6" />
    </>
  ),
  key: (
    <>
      <circle cx="8" cy="15" r="4" />
      <path d="m11 12 9-9M17 6l2 2M14 9l2 2" />
    </>
  ),
};

export interface IconProps extends Omit<ComponentProps<"svg">, "children"> {
  name: IconName;
  title?: string;
}

export function Icon({ name, title, className, ...props }: IconProps) {
  const decorative = !title && !props["aria-label"];

  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      focusable="false"
      aria-hidden={decorative ? true : undefined}
      role={title ? "img" : undefined}
      className={cn("h-[18px] w-[18px] shrink-0", className)}
      {...props}
    >
      {title ? <title>{title}</title> : null}
      {icons[name]}
    </svg>
  );
}
