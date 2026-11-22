import { ArrowDownRight, ArrowUpRight, Inbox } from "lucide-react";

type MetricCardProps = {
  label: string;
  value: string;
  icon: typeof Inbox;
  delta?: number | null;
  note?: string;
};

export function MetricCard({
  label,
  value,
  icon: Icon,
  delta,
  note,
}: MetricCardProps) {
  const hasDelta = typeof delta === "number" && Number.isFinite(delta);
  const positive =
    hasDelta && (label === "Resolved today" ? delta >= 0 : delta <= 0);

  return (
    <article className="group relative overflow-hidden rounded-2xl border border-border/70 bg-card px-4 py-4 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/25 hover:shadow-md sm:px-5">
      <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-primary/35 to-transparent opacity-0 transition-opacity group-hover:opacity-100" />
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-[13px] font-medium text-muted-foreground">
            {label}
          </p>
          <p className="mt-2 text-[30px] font-semibold leading-none tracking-tight tabular-nums sm:text-[32px]">
            {value}
          </p>
        </div>
        <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-primary/10 bg-primary/[0.08] text-primary">
          <Icon className="size-[18px]" aria-hidden="true" />
        </span>
      </div>
      <div className="mt-3 min-h-5 text-xs">
        {hasDelta ? (
          <span
            className={`inline-flex items-center gap-0.5 font-medium ${positive ? "text-emerald-600 dark:text-emerald-400" : "text-red-600 dark:text-red-400"}`}
          >
            {delta >= 0 ? (
              <ArrowUpRight className="size-3.5" />
            ) : (
              <ArrowDownRight className="size-3.5" />
            )}
            {Math.abs(delta)}%
            <span className="ml-1 font-normal text-muted-foreground">
              vs. yesterday
            </span>
          </span>
        ) : (
          <span className="text-muted-foreground">{note}</span>
        )}
      </div>
    </article>
  );
}
