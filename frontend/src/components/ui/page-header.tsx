import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export interface PageHeaderProps {
  title: string;
  description?: string;
  actions?: ReactNode;
  className?: string;
}

export function PageHeader({
  title,
  description,
  actions,
  className,
}: PageHeaderProps) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-start justify-between gap-gutter-lg",
        className,
      )}
    >
      <div className="flex min-w-0 flex-col gap-gutter-xs">
        <h1 className="font-headline text-headline-lg text-on-surface">
          {title}
        </h1>
        {description ? (
          <p className="max-w-3xl font-body text-body-md text-on-surface-variant">
            {description}
          </p>
        ) : null}
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-gutter-sm">{actions}</div>
      ) : null}
    </div>
  );
}
