import { forwardRef, type ComponentProps } from "react";

import { cn } from "@/lib/cn";

import { Icon } from "./icon";
import { fieldBaseClassName } from "./input";

export type SelectProps = ComponentProps<"select">;

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { className, children, ...props },
  ref,
) {
  return (
    <div className="relative w-full">
      <select
        ref={ref}
        className={cn(
          fieldBaseClassName,
          "appearance-none pr-9",
          className,
        )}
        {...props}
      >
        {children}
      </select>
      <Icon
        name="chevron-down"
        className="pointer-events-none absolute right-gutter-md top-1/2 h-4 w-4 -translate-y-1/2 text-on-surface-variant"
      />
    </div>
  );
});
