import { forwardRef, type ComponentProps } from "react";

import { cn } from "@/lib/cn";

export const fieldBaseClassName =
  "w-full rounded border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm font-body text-body-md text-on-surface transition-colors duration-state-change ease-state-change placeholder:text-on-surface-variant hover:border-outline focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/25 disabled:cursor-not-allowed disabled:border-outline-variant disabled:bg-surface-container-low disabled:text-on-surface-variant disabled:opacity-70 aria-[invalid=true]:border-error aria-[invalid=true]:focus:border-error aria-[invalid=true]:focus:ring-error/25";

export type InputProps = ComponentProps<"input">;

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { className, type = "text", ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      type={type}
      className={cn(fieldBaseClassName, className)}
      {...props}
    />
  );
});
