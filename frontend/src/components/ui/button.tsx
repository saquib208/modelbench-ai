import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg" | "icon";

const baseClassName =
  "inline-flex items-center justify-center gap-gutter-sm rounded border font-label transition-colors duration-state-change ease-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:pointer-events-none disabled:opacity-50";

const variantClassNames: Record<ButtonVariant, string> = {
  primary:
    "border-primary bg-primary text-on-primary hover:border-primary-container hover:bg-primary-container",
  secondary:
    "border-outline-variant bg-surface-container-lowest text-on-surface hover:bg-surface-container-low",
  ghost:
    "border-transparent bg-transparent text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface",
  danger:
    "border-error bg-error text-on-error hover:border-on-error-container hover:bg-on-error-container",
};

const sizeClassNames: Record<ButtonSize, string> = {
  sm: "min-h-8 px-gutter-md py-gutter-xs text-label-md",
  md: "min-h-9 px-gutter-md py-gutter-xs text-label-md",
  lg: "min-h-10 px-gutter-lg py-gutter-sm text-label-lg",
  icon: "h-8 w-8 p-0",
};

export interface ButtonClassNameOptions {
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
}

export function buttonClassName({
  variant = "primary",
  size = "md",
  className,
}: ButtonClassNameOptions = {}): string {
  return cn(
    baseClassName,
    variantClassNames[variant],
    sizeClassNames[size],
    className,
  );
}

export interface ButtonProps extends ComponentProps<"button"> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={buttonClassName({ variant, size, className })}
      {...props}
    />
  );
}
