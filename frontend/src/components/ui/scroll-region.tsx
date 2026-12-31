"use client";

import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

export interface ScrollRegionProps extends ComponentProps<"div"> {
  label: string;
  axis?: "x" | "y" | "both";
  stickyHeader?: boolean;
}

/**
 * Keyboard-focusable scroll container with the app's subtle scrollbar.
 * Use `stickyHeader` when the region wraps a table with a `<thead>`.
 */
export function ScrollRegion({
  label,
  axis = "y",
  stickyHeader = false,
  className,
  children,
  ...props
}: ScrollRegionProps) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className={cn(
        "scrollbar-subtle min-h-0 overscroll-contain focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary",
        axis === "y" && "overflow-y-auto overflow-x-hidden",
        axis === "x" && "overflow-x-auto overflow-y-hidden",
        axis === "both" && "overflow-auto",
        stickyHeader &&
          "[&_thead_th]:sticky [&_thead_th]:top-0 [&_thead_th]:z-10 [&_thead_th]:border-b [&_thead_th]:border-outline-variant [&_thead_th]:bg-surface-container-lowest",
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}
