import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Icon, type IconName } from "./icon";

export interface EmptyStateProps {
  title: string;
  description?: string;
  icon?: IconName;
  action?: ReactNode;
  compact?: boolean;
  className?: string;
}

export function EmptyState({
  title,
  description,
  icon = "layers",
  action,
  compact = false,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-gutter-md rounded-md border border-dashed border-outline-variant bg-surface-container-lowest px-gutter-lg text-center",
        compact ? "py-gutter-xl" : "py-16",
        className,
      )}
    >
      <span
        className="flex h-12 w-12 items-center justify-center rounded-lg border border-primary-tint bg-primary-soft text-primary"
        aria-hidden="true"
      >
        <Icon name={icon} className="h-6 w-6" />
      </span>
      <div className="flex max-w-md flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          {title}
        </h2>
        {description ? (
          <p className="font-body text-body-md text-on-surface-variant">
            {description}
          </p>
        ) : null}
      </div>
      {action ? <div className="pt-gutter-xs">{action}</div> : null}
    </div>
  );
}
