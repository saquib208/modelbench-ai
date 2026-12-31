import { cn } from "@/lib/cn";

export type StatusTone = "success" | "warning" | "error" | "neutral";

const dotClassNames: Record<StatusTone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  error: "bg-error",
  neutral: "bg-outline",
};

const textClassNames: Record<StatusTone, string> = {
  success: "text-success",
  warning: "text-warning",
  error: "text-error",
  neutral: "text-on-surface-variant",
};

export interface StatusIndicatorProps {
  tone?: StatusTone;
  label: string;
  className?: string;
  title?: string;
}

export function StatusIndicator({
  tone = "neutral",
  label,
  className,
  title,
}: StatusIndicatorProps) {
  return (
    <span
      role="status"
      title={title}
      className={cn(
        "inline-flex items-center gap-gutter-xs font-label text-label-sm",
        textClassNames[tone],
        className,
      )}
    >
      <span
        className={cn("h-1.5 w-1.5 shrink-0 rounded-full", dotClassNames[tone])}
        aria-hidden="true"
      />
      {label}
    </span>
  );
}
