import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

export type BadgeVariant =
  | "neutral"
  | "primary"
  | "success"
  | "warning"
  | "error"
  | "outline";

const variantClassNames: Record<BadgeVariant, string> = {
  neutral: "bg-surface-container-low text-on-surface-variant",
  primary: "bg-primary-tint text-on-primary-tint",
  success: "bg-success-container text-on-success-container",
  warning: "bg-warning-container text-on-warning-container",
  error: "bg-error-container text-on-error-container",
  outline:
    "border border-outline-variant bg-surface-container-lowest text-on-surface-variant",
};

const dotClassNames: Record<BadgeVariant, string> = {
  neutral: "bg-outline",
  primary: "bg-primary",
  success: "bg-success",
  warning: "bg-warning",
  error: "bg-error",
  outline: "bg-outline",
};

export interface BadgeProps extends ComponentProps<"span"> {
  variant?: BadgeVariant;
  dot?: boolean;
}

export function Badge({
  variant = "neutral",
  dot = false,
  className,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-gutter-xs whitespace-nowrap rounded-full px-gutter-sm py-0.5 font-label text-label-sm",
        variantClassNames[variant],
        className,
      )}
      {...props}
    >
      {dot ? (
        <span
          className={cn("h-1.5 w-1.5 shrink-0 rounded-full", dotClassNames[variant])}
          aria-hidden="true"
        />
      ) : null}
      {children}
    </span>
  );
}
