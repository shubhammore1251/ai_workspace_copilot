import type { ReactNode, ElementType } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  ChartNoAxesCombined,
  CheckCircle2,
  Lightbulb,
  ListChecks,
  ExternalLink,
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

function humanizeStatus(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/\\b\\w/g, (character) => character.toUpperCase());
}

const METRIC_LABELS: Record<string, string> = {
  total_tickets: "Tickets received",
  total_tickets_change_pct: "Change from last period",
  awaiting_review_tickets: "Waiting for review",
  resolution_rate: "Resolved",
  urgent_count: "Urgent tickets",
  high_count: "High-priority tickets",
  total_urgent_high: "Urgent and high-priority",
  spike_date_window: "Increase started",
  affected_categories: "Most affected areas",
  evidence_of_multiple_categories: "Pattern",
  tickets_created_on: "Tickets reported",
};

function formatKeyPoint(point: string) {
  const separator = point.indexOf(":");
  if (separator < 0) {
    return { label: "", value: point.replaceAll("_", " ") };
  }

  const rawLabel = point.slice(0, separator).trim().toLowerCase();
  let value = point.slice(separator + 1).trim();
  const label =
    METRIC_LABELS[rawLabel] ??
    humanizeStatus(rawLabel).replace(/\\bPct\\b/g, "change (%)");

  if (rawLabel.endsWith("_pct") && value && !value.endsWith("%")) {
    value = `${value}%`;
  } else if (rawLabel === "resolution_rate" && value && !value.endsWith("%")) {
    value = `${value}%`;
  }

  return { label, value };
}

function EvidenceLinks({ item }: { item: GeneratedInsightItem }) {
  const tickets = item.evidence?.tickets ?? [];
  if (!tickets.length) return null;

  return (
    <details className="group mt-3 overflow-hidden rounded-xl border border-border/70">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 bg-muted/20 px-3 py-2.5 text-xs hover:bg-muted/35 [&::-webkit-details-marker]:hidden">
        <span className="font-semibold text-foreground">
          View supporting tickets
        </span>
        <span className="flex items-center gap-2 text-muted-foreground">
          {tickets.length} {tickets.length === 1 ? "ticket" : "tickets"}
          <span
            className="transition-transform group-open:rotate-180"
            aria-hidden="true"
          >
            ⌄
          </span>
        </span>
      </summary>
      <div className="divide-y divide-border/60 border-t border-border/60">
        {tickets.map((ticket) => (
          <div
            key={ticket.ticket_id}
            className="grid grid-cols-1 gap-2 px-3 py-2.5 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center"
          >
            <div className="min-w-0">
              <Link
                href={`/inbox/${encodeURIComponent(ticket.ticket_id)}`}
                className="inline-flex max-w-full items-center gap-1 text-sm font-medium text-foreground transition-colors hover:text-primary"
                title={ticket.subject || "Open ticket"}
              >
                <span className="truncate">
                  {ticket.subject || "Untitled ticket"}
                </span>
                <ExternalLink
                  className="size-3 shrink-0 opacity-50"
                  aria-hidden="true"
                />
              </Link>
              <p className="mt-0.5 truncate text-xs text-muted-foreground">
                {[
                  ticket.category,
                  ticket.created_at
                    ? new Date(ticket.created_at).toLocaleDateString()
                    : null,
                ]
                  .filter(Boolean)
                  .join(" · ") || "Support ticket"}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 sm:justify-end">
              {ticket.priority && (
                <span className="rounded-full border border-border/70 bg-muted/40 px-2 py-0.5 text-[10px] font-medium capitalize text-muted-foreground">
                  {ticket.priority}
                </span>
              )}
              <span className="rounded-full border border-border/70 bg-muted/40 px-2 py-0.5 text-[10px] font-medium text-muted-foreground">
                {humanizeStatus(ticket.status)}
              </span>
            </div>
          </div>
        ))}
      </div>
    </details>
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
  const points = recommendation ? [] : (item.key_points ?? []);
  const steps = recommendation ? (item.action_steps ?? []).slice(0, 3) : [];
  const formattedPoints = points.slice(0, 3).map(formatKeyPoint);

  return (
    <article className="rounded-xl border border-border/80 bg-card p-4">
      <div className="flex items-start gap-3">
        <span
          className={`mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg ${
            recommendation
              ? "bg-amber-500/10 text-amber-600 dark:text-amber-400"
              : "bg-primary/10 text-primary"
          }`}
        >
          {recommendation ? (
            <Lightbulb className="size-4" aria-hidden="true" />
          ) : (
            <AlertCircle className="size-4" aria-hidden="true" />
          )}
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold leading-5">{item.title}</h3>
          {description && (
            <p className="mt-1 text-[13px] leading-5 text-muted-foreground">
              {description}
            </p>
          )}
        </div>
      </div>

      {!recommendation && formattedPoints.length > 0 && (
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {formattedPoints.map((point, index) => (
            <div
              key={`${index}-${point.label}-${point.value}`}
              className="min-w-0 rounded-lg bg-muted/25 px-3 py-2"
            >
              {point.label ? (
                <>
                  <p className="text-[11px] text-muted-foreground">
                    {point.label}
                  </p>
                  <p className="mt-0.5 break-words text-sm font-semibold text-foreground">
                    {point.value}
                  </p>
                </>
              ) : (
                <p className="text-xs leading-5 text-foreground">
                  {point.value}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      {recommendation && steps.length > 0 && (
        <div className="mt-3 rounded-lg bg-muted/25 px-3 py-2.5">
          <p className="mb-1.5 flex items-center gap-2 text-xs font-semibold text-foreground">
            <ListChecks
              className="size-3.5 text-amber-600"
              aria-hidden="true"
            />
            Next steps
          </p>
          <ol className="space-y-1">
            {steps.map((step, index) => (
              <li
                key={`${index}-${step}`}
                className="flex gap-2 text-xs leading-5 text-muted-foreground"
              >
                <span className="shrink-0 font-medium tabular-nums text-foreground/70">
                  {index + 1}.
                </span>
                <span>{step}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      {supportingText && (
        <p className="mt-3 border-l-2 border-primary/30 pl-3 text-xs leading-5 text-muted-foreground">
          <span className="font-semibold text-foreground">
            {recommendation ? "Why it matters: " : "Why this matters: "}
          </span>
          {supportingText}
        </p>
      )}

      {recommendation && item.expected_outcome && (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-emerald-500/15 bg-emerald-500/[0.04] px-3 py-2">
          <CheckCircle2
            className="mt-0.5 size-3.5 shrink-0 text-emerald-600 dark:text-emerald-400"
            aria-hidden="true"
          />
          <p className="text-xs leading-5 text-muted-foreground">
            <span className="font-semibold text-foreground">Look for: </span>
            {item.expected_outcome}
          </p>
        </div>
      )}

      <EvidenceLinks item={item} />
    </article>
  );
}
