import { cn } from "@/lib/utils";

function SkeletonBlock({
  className,
}: {
  className?: string;
}) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-pulse rounded-md bg-muted", className)}
    />
  );
}

function SkeletonPanel({ className }: { className?: string }) {
  return (
    <div className={cn("rounded-xl border bg-card p-5", className)}>
      <SkeletonBlock className="h-4 w-32" />
      <SkeletonBlock className="mt-2 h-3 w-48 max-w-full" />
      <div className="mt-6 space-y-3">
        <SkeletonBlock className="h-3 w-full" />
        <SkeletonBlock className="h-3 w-[88%]" />
        <SkeletonBlock className="h-3 w-[72%]" />
      </div>
    </div>
  );
}

export function TicketDetailSkeleton() {
  return (
    <main
      role="status"
      aria-label="Loading ticket"
      aria-busy="true"
      className="mx-auto w-full max-w-[1600px] space-y-6"
    >
      <div className="space-y-4">
        <SkeletonBlock className="h-4 w-28" />
        <div className="flex flex-col gap-4 border-b pb-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1 space-y-3">
            <SkeletonBlock className="h-3 w-64 max-w-full" />
            <SkeletonBlock className="h-8 w-[min(34rem,90%)]" />
            <div className="flex gap-2">
              <SkeletonBlock className="h-6 w-20 rounded-full" />
              <SkeletonBlock className="h-6 w-20 rounded-full" />
              <SkeletonBlock className="h-6 w-24 rounded-full" />
            </div>
          </div>
          <div className="flex gap-2">
            <SkeletonBlock className="h-9 w-28" />
            <SkeletonBlock className="h-9 w-24" />
            <SkeletonBlock className="h-9 w-28" />
          </div>
        </div>
      </div>

      <div className="flex gap-2">
        <SkeletonBlock className="h-9 w-24" />
        <SkeletonBlock className="h-9 w-36" />
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="min-w-0 space-y-5 xl:col-span-2">
          <SkeletonPanel />
          <SkeletonPanel />
          <div className="rounded-xl border bg-card p-5">
            <div className="flex items-center justify-between gap-4">
              <div className="space-y-2">
                <SkeletonBlock className="h-4 w-36" />
                <SkeletonBlock className="h-3 w-64 max-w-full" />
              </div>
              <SkeletonBlock className="h-6 w-24 rounded-full" />
            </div>
            <SkeletonBlock className="mt-6 h-56 w-full rounded-lg" />
            <div className="mt-4 flex gap-2">
              <SkeletonBlock className="h-9 w-28" />
              <SkeletonBlock className="h-9 w-24" />
              <SkeletonBlock className="h-9 w-20" />
            </div>
          </div>
        </div>
        <aside className="space-y-5">
          <SkeletonPanel />
          <SkeletonPanel />
          <SkeletonPanel />
        </aside>
      </div>
      <span className="sr-only">Loading ticket details…</span>
    </main>
  );
}

export function AuthFormSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading form"
      aria-busy="true"
      className="space-y-5"
    >
      <SkeletonBlock className="h-11 w-full rounded-lg" />
      <SkeletonBlock className="h-11 w-full rounded-lg" />
      <SkeletonBlock className="h-11 w-full rounded-lg" />
      <div className="flex items-center justify-between gap-4">
        <SkeletonBlock className="h-4 w-28" />
        <SkeletonBlock className="h-4 w-24" />
      </div>
      <SkeletonBlock className="h-11 w-full rounded-lg" />
      <SkeletonBlock className="mx-auto h-3 w-44" />
      <span className="sr-only">Loading form…</span>
    </div>
  );
}
