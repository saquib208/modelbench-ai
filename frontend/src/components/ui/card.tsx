import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

const paddingClassNames = {
  none: "",
  sm: "p-gutter-md",
  md: "p-gutter-lg",
  lg: "p-gutter-xl",
} as const;

export interface CardProps extends ComponentProps<"div"> {
  padding?: keyof typeof paddingClassNames;
}

export function Card({
  padding = "md",
  className,
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        "rounded-md border border-outline-variant bg-surface-container-lowest",
        paddingClassNames[padding],
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn("flex flex-col gap-gutter-xs", className)}
      {...props}
    />
  );
}

export function CardTitle({
  className,
  ...props
}: ComponentProps<"h2">) {
  return (
    <h2
      className={cn(
        "font-headline text-headline-sm text-on-surface",
        className,
      )}
      {...props}
    />
  );
}

export function CardDescription({
  className,
  ...props
}: ComponentProps<"p">) {
  return (
    <p
      className={cn("font-body text-body-sm text-on-surface-variant", className)}
      {...props}
    />
  );
}

export function CardContent({ className, ...props }: ComponentProps<"div">) {
  return <div className={cn("min-w-0", className)} {...props} />;
}

export function CardFooter({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center gap-gutter-sm border-t border-outline-variant pt-gutter-md",
        className,
      )}
      {...props}
    />
  );
}
