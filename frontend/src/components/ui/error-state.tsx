import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Icon } from "./icon";

export interface ErrorStateProps {
  title?: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

export function ErrorState({
  title = "Something went wrong",
  description = "The requested view could not be loaded. Try again, or return to another part of the workspace.",
  action,
  className,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center gap-gutter-md rounded-md border border-error/25 bg-surface-container-lowest px-gutter-lg py-16 text-center",
        className,
      )}
    >
      <span
        className="flex h-12 w-12 items-center justify-center rounded-lg bg-error-container text-error"
        aria-hidden="true"
      >
        <Icon name="alert-triangle" className="h-6 w-6" />
      </span>
      <div className="flex max-w-md flex-col gap-gutter-xs">
        <h2 className="font-headline text-headline-md text-on-surface">
          {title}
        </h2>
        <p className="font-body text-body-md text-on-surface-variant">
          {description}
        </p>
      </div>
      {action ? (
        <div className="flex flex-wrap items-center justify-center gap-gutter-sm pt-gutter-xs">
          {action}
        </div>
      ) : null}
    </div>
  );
}
