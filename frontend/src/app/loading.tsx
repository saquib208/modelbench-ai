import { Skeleton } from "@/components/ui";

export default function Loading() {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className="flex flex-col gap-gutter-xl"
    >
      <span className="sr-only">Loading page</span>

      <div className="flex flex-wrap items-start justify-between gap-gutter-lg">
        <div className="flex w-full max-w-xl flex-col gap-gutter-sm">
          <Skeleton className="h-8 w-56 max-w-full" />
          <Skeleton className="h-4 w-full" />
        </div>
        <Skeleton className="h-6 w-24 rounded-full" />
      </div>

      <div className="rounded-md border border-outline-variant bg-surface-container-lowest p-gutter-lg">
        <div className="flex flex-col items-center gap-gutter-md py-12">
          <Skeleton className="h-12 w-12 rounded-lg" />
          <Skeleton className="h-6 w-64 max-w-full" />
          <Skeleton className="h-4 w-80 max-w-full" />
          <Skeleton className="h-4 w-48 max-w-full" />
        </div>
      </div>
    </div>
  );
}
