import type { ReactNode, ElementType } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  ChartNoAxesCombined,
  Lightbulb,
} from "lucide-react";
import type { GeneratedInsightItem } from "@/lib/api/services/insights";

export const COLORS = {
  primary: "#1973F4",
  secondary: "#70A9FF",
  teal: "#20B8A5",
  warning: "#F5A623",
  danger: "#EF5B6C",
  muted: "#94A3B8",
};

export const CHART_COLORS = [
  COLORS.primary,
  COLORS.teal,
  COLORS.secondary,
  COLORS.warning,
  COLORS.danger,
  COLORS.muted,
];

export function formatNumber(value: number) {
  return new Intl.NumberFormat().format(value);
}

export function formatHours(value: number | null) {
  if (value == null || !Number.isFinite(value)) return "—";
  if (value < 1) return `${Math.round(value * 60)}m`;
  return `${value.toFixed(1)}h`;
}

export function formatDate(value: string) {
  const date = new Date(`${value}T00:00:00`);
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(date);
}

export function ChangeText({
  value,
  suffix = "%",
  neutralLabel,
}: {
  value: number | null;
  suffix?: string;
  neutralLabel: string;
}) {
  if (value == null) {
    return (
      <span className="text-xs text-muted-foreground">{neutralLabel}</span>
    );
  }
  const positive = value > 0;
  const negative = value < 0;
  return (
    <span
      className={`inline-flex items-center gap-1 text-xs ${positive ? "text-emerald-600 dark:text-emerald-400" : negative ? "text-rose-600 dark:text-rose-400" : "text-muted-foreground"}`}
    >
      {positive ? (
        <ArrowUpRight className="size-3" />
      ) : negative ? (
        <ArrowDownRight className="size-3" />
      ) : null}
      {Math.abs(value)}
      {suffix} vs previous period
    </span>
  );
}

export function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
}: {
  label: string;
  value: string;
  detail: ReactNode;
  icon: ElementType;
}) {
  return (
    <article className="rounded-2xl border bg-card p-5 shadow-card">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-muted-foreground">{label}</p>
        <span className="grid size-9 place-items-center rounded-xl bg-primary/10 text-primary">
          <Icon className="size-[18px]" />
        </span>
      </div>
      <p className="mt-3 text-3xl font-semibold tracking-tight tabular-nums">
        {value}
      </p>
      <div className="mt-1 min-h-4">{detail}</div>
    </article>
  );
}

export function ChartEmpty({ message }: { message: string }) {
  return (
    <div className="flex h-full min-h-56 items-center justify-center rounded-xl border border-dashed bg-muted/10 px-6 text-center">
      <div className="max-w-xs">
        <ChartNoAxesCombined className="mx-auto mb-3 size-6 text-muted-foreground/70" />
        <p className="text-sm font-medium">No data available</p>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">
          {message}
        </p>
      </div>
    </div>
  );
}

export function ChartTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ name?: string; value?: number; color?: string }>;
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md">
      {label && <p className="mb-1 font-medium">{label}</p>}
      {payload.map((item, index) => (
        <p key={`${item.name}-${index}`} className="flex items-center gap-2">
          <span
            className="size-2 rounded-full"
            style={{ backgroundColor: item.color }}
          />
          {item.name}: <strong>{formatNumber(Number(item.value ?? 0))}</strong>
        </p>
      ))}
    </div>
  );
}

export function EvidenceLinks({ item }: { item: GeneratedInsightItem }) {
  const tickets = item.evidence?.tickets ?? [];
  if (!tickets.length) return null;
  return (
    <div className="mt-3 border-t pt-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">
        Supporting tickets ({tickets.length})
      </p>
      <div className="flex flex-wrap gap-2">
        {tickets.map((ticket) => (
          <Link
            key={ticket.ticket_id}
            href={`/inbox/${encodeURIComponent(ticket.ticket_id)}`}
            className="max-w-full truncate rounded-md border px-2 py-1 text-xs text-primary hover:bg-primary/5"
            title={ticket.subject}
          >
            {ticket.ticket_id}
          </Link>
        ))}
      </div>
    </div>
  );
}

export function InsightCard({
  item,
  recommendation = false,
}: {
  item: GeneratedInsightItem;
  recommendation?: boolean;
}) {
  const description = recommendation
    ? (item.description ?? item.summary ?? "")
    : (item.summary ?? item.description ?? "");
  const supportingText = recommendation
    ? (item.rationale ?? item.implication)
    : (item.implication ?? item.rationale);

  return (
    <article className="rounded-xl border bg-card p-4">
      <div className="flex items-start gap-2">
        <span
          className={`mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg ${recommendation ? "bg-amber-500/10 text-amber-600" : "bg-primary/10 text-primary"}`}
        >
          {recommendation ? (
            <Lightbulb className="size-4" />
          ) : (
            <AlertCircle className="size-4" />
          )}
        </span>
        <div className="min-w-0">
          <h3 className="text-sm font-semibold">{item.title}</h3>
          <p className="mt-1 text-sm leading-6 text-muted-foreground">
            {description}
          </p>
          {supportingText && (
            <p className="mt-2 text-sm leading-6">{supportingText}</p>
          )}
        </div>
      </div>
      <EvidenceLinks item={item} />
    </article>
  );
}

