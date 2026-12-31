import { cn } from "@/lib/cn";

export function BrandMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "flex h-7 w-7 shrink-0 items-center justify-center rounded bg-primary",
        className,
      )}
      aria-hidden="true"
    >
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <rect x="2" y="2" width="5" height="5" rx="1" fill="#FFFFFF" />
        <rect
          x="9"
          y="2"
          width="5"
          height="5"
          rx="1"
          fill="#FFFFFF"
          fillOpacity="0.6"
        />
        <rect
          x="2"
          y="9"
          width="5"
          height="5"
          rx="1"
          fill="#FFFFFF"
          fillOpacity="0.6"
        />
        <rect x="9" y="9" width="5" height="5" rx="1" fill="#FFFFFF" />
      </svg>
    </span>
  );
}
