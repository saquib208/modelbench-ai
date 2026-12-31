import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export interface FormFieldProps {
  id: string;
  label: ReactNode;
  children: ReactNode;
  hint?: ReactNode;
  error?: ReactNode;
  required?: boolean;
  className?: string;
  labelClassName?: string;
}

/**
 * Presentational field wrapper. Pass `id` to the input control and reference
 * `${id}-hint` / `${id}-error` through its `aria-describedby` when needed.
 */
export function FormField({
  id,
  label,
  children,
  hint,
  error,
  required = false,
  className,
  labelClassName,
}: FormFieldProps) {
  return (
    <div className={cn("flex flex-col gap-gutter-xs", className)}>
      <label
        htmlFor={id}
        className={cn(
          "font-label text-label-md text-on-surface",
          labelClassName,
        )}
      >
        {label}
        {required ? (
          <span className="text-error" aria-hidden="true">
            {" "}
            *
          </span>
        ) : null}
      </label>
      {children}
      {hint ? (
        <p
          id={`${id}-hint`}
          className="font-body text-body-sm text-on-surface-variant"
        >
          {hint}
        </p>
      ) : null}
      {error ? (
        <p
          id={`${id}-error`}
          role="alert"
          className="font-body text-body-sm text-error"
        >
          {error}
        </p>
      ) : null}
    </div>
  );
}
