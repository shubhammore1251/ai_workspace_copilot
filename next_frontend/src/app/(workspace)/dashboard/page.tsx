"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  ChevronRight,
  Clock3,
  Inbox,
  RefreshCw,
  Ticket,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { useWorkspaceSession } from "@/components/providers/workspace-session-provider";
import { MetricCard } from "@/components/dashboard/dashboard-metric-card";
import { WorkflowActivityCard } from "@/components/dashboard/workflow-activity-card";
import {
  dashboardApi,
  type DashboardSummary,
  type DashboardTicket,
} from "@/lib/api/services/dashboard";
import {
  automationsApi,
  type WorkflowRun,
} from "@/lib/api/services/automations";
import {
  categoryColors,
  displayName,
  formatDate,
  greeting,
  humanize,
  initials,
  priorityClass,
  relativeTime,
  statusClass,
} from "@/lib/dashboard/dashboard-utils";

const WORKFLOW_RUN_LIMIT = 4;
const RECENT_TICKET_LIMIT = 5;

function getRecentTickets(payload: unknown): DashboardTicket[] {
  if (Array.isArray(payload)) return payload as DashboardTicket[];
  if (
    payload &&
    typeof payload === "object" &&
    "items" in payload &&
    Array.isArray(payload.items)
  ) {
    return payload.items as DashboardTicket[];
  }
  return [];
}

function RecentTicketsCard({
  tickets,
  loading,
}: {
  tickets: DashboardTicket[];
  loading: boolean;
}) {
  return (
    <section
      aria-labelledby="recent-tickets-heading"
      className="min-w-0 overflow-hidden rounded-2xl border border-border/70 bg-card shadow-sm"
    >
      <div className="flex items-center justify-between gap-3 border-b border-border/70 px-4 py-4 sm:px-5">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary/[0.09] text-primary">
            <Ticket className="size-[18px]" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <h2 id="recent-tickets-heading" className="text-sm font-semibold">
              Recent tickets
            </h2>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Latest customer support requests
            </p>
          </div>
        </div>
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="h-8 shrink-0 px-2.5"
        >
          <Link href="/inbox">
            View all <ChevronRight className="ml-1 size-3.5" />
          </Link>
        </Button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[620px] text-left text-sm">
          <thead>
            <tr className="border-b border-border/60 bg-muted/25 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
              <th className="px-4 py-3 font-medium sm:px-5">Customer</th>
              <th className="px-3 py-3 font-medium">Subject</th>
              <th className="px-3 py-3 font-medium">Priority</th>
              <th className="px-3 py-3 font-medium">Status</th>
              <th className="px-4 py-3 text-right font-medium sm:px-5">
                Updated
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border/60">
            {tickets.slice(0, RECENT_TICKET_LIMIT).map((ticket) => {
              const customer = displayName(ticket.customer_email);

              return (
                <tr
                  key={ticket.id}
                  className="group transition-colors hover:bg-muted/30"
                >
                  <td className="whitespace-nowrap px-4 py-3 sm:px-5">
                    <div className="flex items-center gap-2.5">
                      <Avatar className="size-7">
                        <AvatarFallback className="bg-primary/[0.09] text-[10px] font-semibold text-primary">
                          {initials(customer)}
                        </AvatarFallback>
                      </Avatar>
                      <span className="max-w-[130px] truncate text-[13px] font-medium">
                        {customer}
                      </span>
                    </div>
                  </td>
                  <td className="max-w-[260px] px-3 py-3">
                    <Link
                      href={`/inbox/${ticket.id}`}
                      className="block truncate text-[13px] font-medium transition-colors group-hover:text-primary"
                    >
                      {ticket.subject}
                    </Link>
                    <span className="mt-0.5 block truncate text-[11px] text-muted-foreground">
                      {ticket.category
                        ? humanize(ticket.category)
                        : "Uncategorized"}
                      <span aria-hidden="true"> · </span>
                      {humanize(ticket.source)}
                    </span>
                  </td>
                  <td
                    className={`whitespace-nowrap px-3 py-3 text-xs font-medium ${priorityClass(ticket.priority)}`}
                  >
                    {humanize(ticket.priority)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-1 text-[10px] font-medium ${statusClass(ticket.status)}`}
                    >
                      {humanize(ticket.status)}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right text-xs text-muted-foreground sm:px-5">
                    {relativeTime(ticket.updated_at)}
                  </td>
                </tr>
              );
            })}

            {!loading && tickets.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-10 text-center text-sm text-muted-foreground"
                >
                  No tickets found yet.
                </td>
              </tr>
            )}

            {loading && tickets.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-10 text-center text-sm text-muted-foreground"
                >
                  Loading recent tickets…
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [tickets, setTickets] = useState<DashboardTicket[]>([]);
  const [workflowRuns, setWorkflowRuns] = useState<WorkflowRun[]>([]);
  const [workflowRunsError, setWorkflowRunsError] = useState<string | null>(
    null,
  );
  const { session } = useWorkspaceSession();
  const name =
    session?.user?.full_name?.trim() ||
    session?.user?.email?.split("@")[0] ||
    "there";
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    setWorkflowRunsError(null);

    const results = await Promise.allSettled([
      dashboardApi.summary(),
      dashboardApi.recentTickets(),
      automationsApi.runs({ limit: WORKFLOW_RUN_LIMIT, offset: 0 }),
    ]);

    const [summaryResult, ticketsResult, workflowRunsResult] = results;

    if (summaryResult.status === "fulfilled") {
      setSummary(summaryResult.value);
    } else {
      setError("Dashboard analytics could not be loaded.");
    }

    if (ticketsResult.status === "fulfilled") {
      setTickets(getRecentTickets(ticketsResult.value));
    } else {
      setTickets([]);
    }

    if (workflowRunsResult.status === "fulfilled") {
      setWorkflowRuns(
        Array.isArray(workflowRunsResult.value?.data)
          ? workflowRunsResult.value.data.slice(0, WORKFLOW_RUN_LIMIT)
          : [],
      );
    } else {
      setWorkflowRunsError("Workflow activity could not be loaded.");
      setWorkflowRuns([]);
    }

    setLastUpdated(new Date());
    setLoading(false);
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const chartData = useMemo(
    () =>
      (summary?.ticket_volume_last_7_days ?? []).map((item) => ({
        ...item,
        day: new Intl.DateTimeFormat(undefined, { weekday: "short" }).format(
          new Date(`${item.date}T12:00:00`),
        ),
      })),
    [summary],
  );

  const maxCategory = Math.max(
    1,
    ...(summary?.tickets_by_category ?? []).map((item) => item.count),
  );
  const metrics = summary?.tickets;
  const handleRefreshDashboard = () => void loadDashboard();

  return (
    <div className="space-y-5 pb-2">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="min-w-0">
          <p className="mb-1.5 text-xs font-semibold uppercase tracking-[0.14em] text-primary">
            {formatDate(new Date())}
          </p>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-[30px]">
            {greeting()}, {name}
          </h1>
          <p className="mt-1.5 text-sm text-muted-foreground">
            A clear view of your team’s support workload and AI workflows.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {lastUpdated && (
            <span className="mr-1 text-xs text-muted-foreground">
              Updated {relativeTime(lastUpdated.toISOString())}
            </span>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={handleRefreshDashboard}
            disabled={loading}
            className="h-9 rounded-lg"
          >
            <RefreshCw
              className={`size-3.5 ${loading ? "animate-spin" : ""}`}
            />
            Refresh
          </Button>
          <Button asChild size="sm" className="h-9 rounded-lg">
            <Link href="/inbox">
              <Inbox className="size-3.5" />
              Open inbox
            </Link>
          </Button>
        </div>
      </header>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive"
        >
          {error} Check the API connection and try refreshing.
        </div>
      )}

      <section
        aria-label="Support metrics"
        className="grid grid-cols-1 gap-3 sm:grid-cols-2 2xl:grid-cols-4"
      >
        <MetricCard
          label="Open tickets"
          value={
            loading && !metrics ? "—" : (metrics?.open ?? 0).toLocaleString()
          }
          icon={Inbox}
          note="Currently open"
        />
        <MetricCard
          label="Awaiting review"
          value={
            loading && !metrics
              ? "—"
              : (metrics?.pending_review ?? 0).toLocaleString()
          }
          icon={Clock3}
          note="Needs attention"
        />
        <MetricCard
          label="Resolved today"
          value={
            loading && !metrics
              ? "—"
              : (metrics?.resolved_today ?? 0).toLocaleString()
          }
          icon={CheckCircle2}
          delta={metrics?.resolved_change_pct}
        />
        <MetricCard
          label="Total tickets"
          value={
            loading && !metrics ? "—" : (metrics?.total ?? 0).toLocaleString()
          }
          icon={Ticket}
          note="All support tickets"
        />
      </section>

      <WorkflowActivityCard
        runs={workflowRuns}
        loading={loading}
        error={workflowRunsError}
      />

      <RecentTicketsCard tickets={tickets} loading={loading} />

      <div className="grid grid-cols-1 items-stretch gap-4 2xl:grid-cols-[minmax(0,1.55fr)_minmax(350px,0.9fr)]">
        <section className="min-w-0 rounded-2xl border border-border/70 bg-card p-4 shadow-sm sm:p-5">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold">Ticket volume</h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Incoming and resolved tickets over the last 7 days
              </p>
            </div>
            <div className="flex gap-3 pt-1 text-[11px] text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <span className="size-2 rounded-full bg-[#6554f5]" />
                Incoming
              </span>
              <span className="flex items-center gap-1.5">
                <span className="size-2 rounded-full bg-[#16b86a]" />
                Resolved
              </span>
            </div>
          </div>

          <div className="h-[210px] w-full">
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={chartData}
                  margin={{ top: 8, right: 10, left: -18, bottom: 0 }}
                >
                  <CartesianGrid
                    vertical={false}
                    strokeDasharray="3 5"
                    stroke="var(--border)"
                  />
                  <XAxis
                    dataKey="day"
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                    dy={8}
                  />
                  <YAxis
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                    allowDecimals={false}
                    width={30}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "var(--popover)",
                      border: "1px solid var(--border)",
                      borderRadius: 12,
                      color: "var(--popover-foreground)",
                      fontSize: 12,
                      boxShadow: "0 8px 24px rgba(0,0,0,0.12)",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="incoming"
                    name="Incoming"
                    stroke="#7565ff"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 4, strokeWidth: 0 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="resolved"
                    name="Resolved"
                    stroke="#16b86a"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 4, strokeWidth: 0 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="grid h-full place-items-center text-sm text-muted-foreground">
                {loading
                  ? "Loading ticket volume…"
                  : "No ticket volume data for this period."}
              </div>
            )}
          </div>
        </section>

        <section className="min-w-0 rounded-2xl border border-border/70 bg-card p-4 shadow-sm sm:p-5">
          <div className="mb-5">
            <h2 className="text-sm font-semibold">Tickets by category</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Distribution of currently open tickets
            </p>
          </div>

          <div className="space-y-4">
            {(summary?.tickets_by_category ?? []).map((category, index) => (
              <div
                key={category.category}
                className="grid grid-cols-[minmax(90px,118px)_minmax(0,1fr)_28px] items-center gap-3 text-xs"
              >
                <span className="truncate text-muted-foreground">
                  {humanize(category.category)}
                </span>
                <span className="h-2 overflow-hidden rounded-full bg-muted/80">
                  <span
                    className="block h-full rounded-full transition-[width] duration-500"
                    style={{
                      width: `${(category.count / maxCategory) * 100}%`,
                      backgroundColor:
                        categoryColors[index % categoryColors.length],
                    }}
                  />
                </span>
                <span className="text-right font-semibold tabular-nums">
                  {category.count}
                </span>
              </div>
            ))}

            {!loading && !summary?.tickets_by_category.length && (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No open tickets to categorize.
              </p>
            )}

            {loading && !summary?.tickets_by_category.length && (
              <p className="py-8 text-center text-sm text-muted-foreground">
                Loading ticket categories…
              </p>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
