"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  BrainCircuit,
  CalendarDays,
  ChartNoAxesCombined,
  Clock3,
  Lightbulb,
  RefreshCw,
  Ticket,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
  Pill,
  Spinner,
} from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { insightsApi } from "@/lib/api/services/insights";
import type {
  GeneratedInsightItem,
  InsightsOverview,
} from "@/lib/api/services/insights";

const COLORS = {
  primary: "#1973F4",
  secondary: "#70A9FF",
  teal: "#20B8A5",
  warning: "#F5A623",
  danger: "#EF5B6C",
  muted: "#94A3B8",
};

const CHART_COLORS = [
  COLORS.primary,
  COLORS.teal,
  COLORS.secondary,
  COLORS.warning,
  COLORS.danger,
  COLORS.muted,
];

function formatNumber(value: number) {
  return new Intl.NumberFormat().format(value);
}

function formatHours(value: number | null) {
  if (value == null || !Number.isFinite(value)) return "—";
  if (value < 1) return `${Math.round(value * 60)}m`;
  return `${value.toFixed(1)}h`;
}

function formatDate(value: string) {
  const date = new Date(`${value}T00:00:00`);
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(date);
}

function ChangeText({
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

function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
}: {
  label: string;
  value: string;
  detail: React.ReactNode;
  icon: React.ElementType;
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

function ChartEmpty({ message }: { message: string }) {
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

function ChartTooltip({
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

function EvidenceLinks({ item }: { item: GeneratedInsightItem }) {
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

function InsightCard({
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

export default function InsightsPage() {
  const [period, setPeriod] = useState(30);
  const [overview, setOverview] = useState<InsightsOverview | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);

  const loadOverview = useCallback(
    async (signal?: AbortSignal) => {
      setOverviewLoading(true);
      setOverviewError(null);
      try {
        const result = await insightsApi.overview(period, signal);
        setOverview(result);
      } catch (error) {
        if (signal?.aborted) return;
        setOverviewError(
          error instanceof Error
            ? error.message
            : "Unable to load support metrics.",
        );
        setOverview(null);
      } finally {
        if (!signal?.aborted) setOverviewLoading(false);
      }
    },
    [period],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadOverview(controller.signal);
    return () => controller.abort();
  }, [loadOverview]);

  const aiResult = overview?.ai_insights?.result ?? null;
  const aiLoading =
    !!overview?.ai_insights &&
    ["pending", "generating"].includes(overview.ai_insights.status);
  const aiError =
    overview?.ai_insights?.status === "failed" && !aiResult
      ? "AI analysis could not be refreshed. Your previous successful analysis, if available, remains saved."
      : null;

  const metrics = overview?.metrics;
  const volumeData = useMemo(
    () =>
      (overview?.ticket_volume ?? []).map((item) => ({
        ...item,
        label: formatDate(item.date),
      })),
    [overview],
  );
  const resolutionData = (overview?.resolution_distribution ?? []).filter(
    (item) => item.count > 0,
  );
  const categoryData = overview?.categories ?? [];
  const categoryTrendSeries = overview?.category_trends ?? [];
  const categoryTrendMonths = Array.from(
    new Set(
      categoryTrendSeries.flatMap((item) =>
        item.buckets.map((point) => point.date),
      ),
    ),
  ).sort();
  const categoryTrendData = categoryTrendMonths.map((month) => {
    const row: Record<string, string | number> = { month };
    categoryTrendSeries.forEach((item) => {
      row[item.category] =
        item.buckets.find((point) => point.date === month)?.tickets ?? 0;
    });
    return row;
  });
  const priorityData = (overview?.priorities ?? []).map((item) => ({
    name: item.priority.charAt(0).toUpperCase() + item.priority.slice(1),
    count: item.count,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Support Insights"
        description="A decision-focused view of support demand, customer friction, and operational performance."
        actions={
          <div className="flex items-center gap-2">
            <label htmlFor="insights-period" className="sr-only">
              Reporting period
            </label>
            <div className="flex h-9 items-center gap-2 rounded-lg border bg-card px-3 text-sm">
              <CalendarDays className="size-4 text-muted-foreground" />
              <select
                id="insights-period"
                value={period}
                onChange={(event) => setPeriod(Number(event.target.value))}
                className="bg-transparent outline-none"
                disabled={overviewLoading}
              >
                <option value={7}>Last 7 days</option>
                <option value={30}>Last 30 days</option>
                <option value={90}>Last 90 days</option>
              </select>
            </div>
            <Button
              variant="outline"
              size="icon"
              aria-label="Refresh insights"
              onClick={() => void loadOverview()}
              disabled={overviewLoading}
            >
              {overviewLoading ? <Spinner /> : <RefreshCw className="size-4" />}
            </Button>
          </div>
        }
      />

      {overviewError && (
        <ErrorState
          message={overviewError}
          onRetry={() => void loadOverview()}
        />
      )}

      <section className="space-y-4 rounded-2xl border bg-card p-5 shadow-sm">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <BrainCircuit className="size-5 text-primary" />
              <h2 className="text-lg font-semibold tracking-tight">
                AI business insights
              </h2>
              <Pill tone="ai">Evidence-backed</Pill>
            </div>
            <p className="mt-1 text-sm text-muted-foreground">
              What is changing across your support operation, why it matters,
              and where to focus next.
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            {aiLoading ? (
              <>
                <Spinner /> Updating analysis…
              </>
            ) : aiResult?.generated_at ? (
              `Updated ${new Date(aiResult.generated_at).toLocaleString()}`
            ) : (
              "Scheduled analysis · rolling 30 days"
            )}
          </div>
        </div>

        {aiError && (
          <ErrorState message={aiError} onRetry={() => void loadOverview()} />
        )}
        {aiResult?.executive_summary && (
          <div className="rounded-2xl border border-primary/25 bg-primary/[0.045] p-5 shadow-sm">
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-primary">
              Executive summary
            </p>
            <p className="text-sm leading-6">{aiResult.executive_summary}</p>
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <Panel
            title="Business analysis"
            description="AI interpretation of significant trends and operational impact"
          >
            {aiLoading ? (
              <div className="space-y-3">
                <div className="h-20 animate-pulse rounded-lg bg-muted/50" />
                <div className="h-20 animate-pulse rounded-lg bg-muted/50" />
              </div>
            ) : aiResult?.business_insights?.length ? (
              <div className="space-y-3">
                {aiResult.business_insights.map((item, index) => (
                  <InsightCard key={`${item.title}-${index}`} item={item} />
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<AlertCircle className="size-5" />}
                title={
                  aiResult?.status === "available"
                    ? "No significant business changes identified"
                    : "No scheduled analysis is available yet"
                }
                description={
                  aiResult?.status === "available"
                    ? "There is not enough evidence to report a meaningful operational trend yet."
                    : "The scheduled background analysis runs independently of this page. Opening or filtering this report never starts an AI run."
                }
              />
            )}
          </Panel>
          <Panel
            title="Recommended actions"
            description="Practical opportunities to improve support outcomes"
          >
            {aiLoading ? (
              <div className="space-y-3">
                <div className="h-20 animate-pulse rounded-lg bg-muted/50" />
                <div className="h-20 animate-pulse rounded-lg bg-muted/50" />
              </div>
            ) : aiResult?.recommendations.length ? (
              <div className="space-y-3">
                {aiResult.recommendations.map((item, index) => (
                  <InsightCard
                    key={`${item.title}-${index}`}
                    item={item}
                    recommendation
                  />
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<Lightbulb className="size-5" />}
                title={
                  aiResult?.status === "available"
                    ? "No recommendations generated"
                    : "Recommendations will appear here"
                }
                description="Recommendations are returned only when they can be supported by ticket evidence."
              />
            )}
          </Panel>
        </div>
        {aiResult?.status === "available" && (
          <p className="text-right text-xs text-muted-foreground">
            Analysis completed{" "}
            {new Date(aiResult.generated_at).toLocaleString()}
          </p>
        )}
      </section>

      <section
        aria-label="Support performance metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        <MetricCard
          label="Total tickets"
          value={
            overviewLoading
              ? "…"
              : metrics
                ? formatNumber(metrics.total_tickets)
                : "—"
          }
          detail={
            <ChangeText
              value={metrics?.total_tickets_change_pct ?? null}
              neutralLabel="Compared with previous period"
            />
          }
          icon={Ticket}
        />
        <MetricCard
          label="Resolution rate"
          value={
            overviewLoading
              ? "…"
              : metrics?.resolution_rate == null
                ? "—"
                : `${metrics.resolution_rate}%`
          }
          detail={
            <ChangeText
              value={metrics?.resolution_rate_change_pp ?? null}
              suffix=" pp"
              neutralLabel="Resolved tickets / total tickets"
            />
          }
          icon={TrendingUp}
        />
        <MetricCard
          label="Avg. resolution time"
          value={
            overviewLoading
              ? "…"
              : formatHours(metrics?.avg_resolution_time_hours ?? null)
          }
          detail={
            <span className="text-xs text-muted-foreground">
              {metrics?.avg_resolution_time_note ??
                "Time from creation to resolution"}
            </span>
          }
          icon={Clock3}
        />
        <MetricCard
          label="Open tickets"
          value={
            overviewLoading
              ? "…"
              : metrics
                ? formatNumber(metrics.open_tickets)
                : "—"
          }
          detail={
            <span className="text-xs text-muted-foreground">
              {metrics
                ? `${formatNumber(metrics.awaiting_review_tickets)} awaiting review · ${formatNumber(metrics.escalated_tickets)} escalated`
                : "Current unresolved backlog"}
            </span>
          }
          icon={Activity}
        />
      </section>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Panel
          title="Ticket volume trends"
          description={`Incoming tickets over the last ${period} days`}
        >
          <div className="h-64">
            {overviewLoading ? (
              <div className="h-full animate-pulse rounded-xl bg-muted/50" />
            ) : volumeData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={volumeData}
                  margin={{ top: 12, right: 12, left: -18, bottom: 0 }}
                >
                  <CartesianGrid
                    vertical
                    strokeDasharray="4 5"
                    stroke="var(--border)"
                  />
                  <XAxis
                    dataKey="label"
                    tickLine={false}
                    axisLine={false}
                    minTickGap={24}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  />
                  <Tooltip content={<ChartTooltip />} />
                  <Line
                    type="monotone"
                    dataKey="incoming"
                    name="Incoming"
                    stroke={COLORS.primary}
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <ChartEmpty message="No incoming tickets were recorded in this reporting period." />
            )}
          </div>
        </Panel>

        <Panel
          title="Resolution performance"
          description="Ticket status distribution for the selected period"
        >
          <div className="grid min-h-64 grid-cols-1 items-center gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(150px,0.9fr)]">
            <div className="h-60 min-w-0">
              {overviewLoading ? (
                <div className="h-full animate-pulse rounded-xl bg-muted/50" />
              ) : resolutionData.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={resolutionData}
                      dataKey="count"
                      nameKey="status"
                      innerRadius="58%"
                      outerRadius="82%"
                      paddingAngle={2}
                    >
                      {resolutionData.map((entry, index) => (
                        <Cell
                          key={entry.status}
                          fill={CHART_COLORS[index % CHART_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <ChartEmpty message="No ticket status data is available for this period." />
              )}
            </div>
            <div className="space-y-3">
              {overviewLoading ? (
                <div className="h-28 animate-pulse rounded-lg bg-muted/50" />
              ) : (
                (overview?.resolution_distribution ?? []).map((item, index) => (
                  <div
                    key={item.status}
                    className="flex items-center gap-2 text-sm"
                  >
                    <span
                      className="size-2.5 shrink-0 rounded-full"
                      style={{
                        backgroundColor:
                          CHART_COLORS[index % CHART_COLORS.length],
                      }}
                    />
                    <span className="flex-1 text-muted-foreground">
                      {item.status}
                    </span>
                    <span className="font-medium tabular-nums">
                      {formatNumber(item.count)}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </Panel>

        <Panel
          title="Complaint categories"
          description="Which topics are driving customer conversations"
        >
          <div className="h-64">
            {overviewLoading ? (
              <div className="h-full animate-pulse rounded-xl bg-muted/50" />
            ) : categoryData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={categoryData.map((item) => ({
                    name: item.category,
                    count: item.count,
                  }))}
                  layout="vertical"
                  margin={{ top: 4, right: 12, left: 12, bottom: 4 }}
                >
                  <CartesianGrid horizontal={false} stroke="var(--border)" />
                  <XAxis
                    type="number"
                    allowDecimals={false}
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={105}
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  />
                  <Tooltip content={<ChartTooltip />} />
                  <Bar dataKey="count" name="Tickets" radius={[0, 5, 5, 0]}>
                    {categoryData.map((item, index) => (
                      <Cell
                        key={item.category}
                        fill={CHART_COLORS[index % CHART_COLORS.length]}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <ChartEmpty message="No category data is available for this period." />
            )}
          </div>
        </Panel>

        <Panel
          title="Priority distribution"
          description="Ticket volume grouped by priority"
        >
          <div className="h-64">
            {overviewLoading ? (
              <div className="h-full animate-pulse rounded-xl bg-muted/50" />
            ) : priorityData.some((item) => item.count > 0) ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={priorityData}
                  margin={{ top: 12, right: 12, left: -18, bottom: 0 }}
                >
                  <CartesianGrid
                    vertical={false}
                    strokeDasharray="4 5"
                    stroke="var(--border)"
                  />
                  <XAxis
                    dataKey="name"
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  />
                  <Tooltip content={<ChartTooltip />} />
                  <Bar dataKey="count" name="Tickets" radius={[5, 5, 0, 0]}>
                    {priorityData.map((item, index) => (
                      <Cell
                        key={item.name}
                        fill={CHART_COLORS[index % CHART_COLORS.length]}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <ChartEmpty message="No priority data is available for this period." />
            )}
          </div>
        </Panel>
      </div>

      <Panel
        title="Category movement"
        description={
          period <= 30
            ? "Daily ticket volume by category"
            : "Weekly ticket volume by category"
        }
      >
        <div className="h-72">
          {overviewLoading ? (
            <div className="h-full animate-pulse rounded-xl bg-muted/50" />
          ) : categoryTrendData.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={categoryTrendData}
                margin={{ top: 12, right: 12, left: -18, bottom: 0 }}
              >
                <CartesianGrid
                  vertical={false}
                  strokeDasharray="4 5"
                  stroke="var(--border)"
                />
                <XAxis
                  dataKey="month"
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                />
                <YAxis
                  allowDecimals={false}
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                />
                <Tooltip content={<ChartTooltip />} />
                {categoryTrendSeries.map((item, index) => (
                  <Line
                    key={item.category}
                    type="monotone"
                    dataKey={item.category}
                    name={item.category}
                    stroke={CHART_COLORS[index % CHART_COLORS.length]}
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <ChartEmpty message="Category movement will appear as tickets accumulate across reporting days or weeks." />
          )}
        </div>
      </Panel>

      <Panel
        title="Recurring complaint areas"
        description="Categories with the highest ticket volume in the selected reporting window"
      >
        {categoryTrendSeries.length ? (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {categoryTrendSeries.slice(0, 4).map((item) => (
              <div key={item.category} className="rounded-xl border p-3">
                <p className="text-sm font-medium capitalize">
                  {item.category}
                </p>
                <p className="mt-2 text-2xl font-semibold tabular-nums">
                  {formatNumber(item.latest_bucket_tickets)}
                </p>
                <p className="text-xs text-muted-foreground">
                  Tickets in latest reporting bucket
                </p>
                <div className="mt-2">
                  <ChangeText
                    value={item.change_pct}
                    neutralLabel="No previous month comparison"
                  />
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            Category patterns will appear as ticket history accumulates.
          </p>
        )}
      </Panel>
    </div>
  );
}
