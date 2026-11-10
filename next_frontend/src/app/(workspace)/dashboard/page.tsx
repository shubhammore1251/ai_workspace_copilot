"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  ChevronRight,
  Clock3,
  Inbox,
  RefreshCw,
  Sparkles,
  Timer,
  TrendingUp,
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
import { authApi } from "@/lib/api/services/auth";
import {
  dashboardApi,
  type DashboardActivity,
  type DashboardSummary,
  type DashboardTicket,
} from "@/lib/api/services/dashboard";

const categoryColors = [
  "#6554f5",
  "#2693e8",
  "#16b86a",
  "#f59e0b",
  "#36b7d9",
  "#d64ac8",
];

function greeting() {
  const hour = new Date().getHours();
  return hour < 12
    ? "Good morning"
    : hour < 18
      ? "Good afternoon"
      : "Good evening";
}

function formatDate(value: Date) {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(value);
}

function relativeTime(value: string | null) {
  if (!value) return "—";
  const timestamp = new Date(value).getTime();
  if (!Number.isFinite(timestamp)) return "—";
  const seconds = Math.max(0, Math.floor((Date.now() - timestamp) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

function displayName(email: string | null) {
  if (!email) return "Unknown customer";
  const local = email
    .split("@")[0]
    .replace(/[._-]+/g, " ")
    .trim();
  return local.replace(/\b\w/g, (letter) => letter.toUpperCase()) || email;
}

function initials(name: string) {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0])
      .join("")
      .toUpperCase() || "?"
  );
}

function humanize(value: string) {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function statusClass(status: string) {
  const normalized = status.toLowerCase();
  if (normalized === "resolved" || normalized === "completed")
    return "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400";
  if (normalized.includes("review") || normalized === "awaiting_review")
    return "bg-amber-500/10 text-amber-700 dark:text-amber-400";
  if (normalized === "failed" || normalized === "escalated")
    return "bg-red-500/10 text-red-600 dark:text-red-400";
  if (normalized === "running")
    return "bg-violet-500/10 text-violet-600 dark:text-violet-400";
  return "bg-blue-500/10 text-blue-600 dark:text-blue-400";
}

function priorityClass(priority: string) {
  const value = priority.toLowerCase();
  if (value === "urgent") return "text-red-600 dark:text-red-400";
  if (value === "high") return "text-amber-600 dark:text-amber-400";
  if (value === "medium") return "text-blue-600 dark:text-blue-400";
  return "text-muted-foreground";
}

function MetricCard({
  label,
  value,
  icon: Icon,
  delta,
  note,
}: {
  label: string;
  value: string;
  icon: typeof Inbox;
  delta?: number | null;
  note?: string;
}) {
  const hasDelta = typeof delta === "number" && Number.isFinite(delta);
  const positive =
    hasDelta && (label === "Resolved today" ? delta >= 0 : delta <= 0);
  return (
    <article className="rounded-xl border bg-card p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">{label}</p>
        <span className="grid size-9 place-items-center rounded-full bg-primary/8 text-primary">
          <Icon className="size-[17px]" />
        </span>
      </div>
      <p className="mt-2 text-[30px] font-semibold leading-none tracking-tight tabular-nums">
        {value}
      </p>
      <div className="mt-4 min-h-5 text-xs">
        {hasDelta ? (
          <span
            className={`inline-flex items-center gap-0.5 rounded-md px-1.5 py-1 font-semibold ${positive ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400" : "bg-red-500/10 text-red-600 dark:text-red-400"}`}
          >
            {delta >= 0 ? (
              <ArrowUpRight className="size-3" />
            ) : (
              <ArrowDownRight className="size-3" />
            )}
            {Math.abs(delta)}%
          </span>
        ) : (
          <span className="text-muted-foreground">
            {note ?? "Live workspace data"}
          </span>
        )}
        {hasDelta && (
          <span className="ml-2 text-muted-foreground">vs. yesterday</span>
        )}
      </div>
    </article>
  );
}

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [tickets, setTickets] = useState<DashboardTicket[]>([]);
  const [activity, setActivity] = useState<DashboardActivity[]>([]);
  const [name, setName] = useState("there");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    const results = await Promise.allSettled([
      dashboardApi.summary(),
      dashboardApi.recentTickets(),
      dashboardApi.aiActivity(),
      authApi.session(),
    ]);
    const [summaryResult, ticketsResult, activityResult, sessionResult] =
      results;
    if (summaryResult.status === "fulfilled") setSummary(summaryResult.value);
    else setError("Dashboard analytics could not be loaded.");
    if (ticketsResult.status === "fulfilled") {
      const ticketPayload: unknown = ticketsResult.value;
      const ticketItems = Array.isArray(ticketPayload)
        ? ticketPayload
        : typeof ticketPayload === "object" &&
            ticketPayload !== null &&
            "items" in ticketPayload &&
            Array.isArray(ticketPayload.items)
          ? ticketPayload.items
          : [];
      setTickets(ticketItems as DashboardTicket[]);
    }
    if (activityResult.status === "fulfilled") {
      const activityPayload: unknown = activityResult.value;
      const activityItems = Array.isArray(activityPayload)
        ? activityPayload
        : typeof activityPayload === "object" &&
            activityPayload !== null &&
            "items" in activityPayload &&
            Array.isArray(activityPayload.items)
          ? activityPayload.items
          : [];
      setActivity(activityItems as DashboardActivity[]);
    }
    if (sessionResult.status === "fulfilled") {
      setName(
        sessionResult.value.user.full_name?.trim() ||
          sessionResult.value.user.email.split("@")[0] ||
          "there",
      );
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

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <p className="mb-1 text-sm font-medium text-primary">
            {formatDate(new Date())}
          </p>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-[28px]">
            {greeting()}, {name}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Here’s what’s happening with your support team today.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs text-muted-foreground">
            {lastUpdated
              ? `Updated ${relativeTime(lastUpdated.toISOString())}`
              : ""}
          </span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadDashboard()}
            disabled={loading}
          >
            <RefreshCw
              className={`size-3.5 ${loading ? "animate-spin" : ""}`}
            />{" "}
            Refresh
          </Button>
          <Button asChild variant="outline" size="sm">
            <Link href="/inbox">
              <Inbox /> Open inbox
            </Link>
          </Button>
          <Button asChild size="sm">
            <Link href="/knowledge">
              <Sparkles /> Manage knowledge
            </Link>
          </Button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive"
        >
          {error} Check the API connection and try refreshing.
        </div>
      )}

      <section
        aria-label="Support metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-4"
      >
        <MetricCard
          label="Open tickets"
          value={
            loading && !metrics ? "—" : (metrics?.open ?? 0).toLocaleString()
          }
          icon={Inbox}
          note="Current open ticket count"
        />
        <MetricCard
          label="Awaiting review"
          value={
            loading && !metrics
              ? "—"
              : (metrics?.pending_review ?? 0).toLocaleString()
          }
          icon={Clock3}
          note="Current review queue"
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
          label="Avg. draft time"
          value="—"
          icon={Timer}
          note="Not tracked by current data model"
        />
      </section>

      <div className="grid grid-cols-1 items-start gap-5 2xl:grid-cols-[minmax(0,1.55fr)_minmax(340px,1fr)]">
        <div className="space-y-5">
          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-[15px] font-semibold">Ticket volume</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Incoming vs. resolved tickets over the last 7 days
                </p>
              </div>
              <span className="rounded-lg border px-3 py-1.5 text-xs text-muted-foreground">
                Last 7 days
              </span>
            </div>
            <div className="mb-3 flex gap-5 text-xs text-muted-foreground">
              <span className="flex items-center gap-2">
                <span className="size-2 rounded-full bg-[#6554f5]" />
                Incoming
              </span>
              <span className="flex items-center gap-2">
                <span className="size-2 rounded-full bg-[#16b86a]" />
                Resolved
              </span>
            </div>
            <div className="h-[270px] w-full">
              {chartData.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={chartData}
                    margin={{ top: 12, right: 12, left: -18, bottom: 0 }}
                  >
                    <CartesianGrid
                      vertical
                      strokeDasharray="4 5"
                      stroke="var(--border)"
                    />
                    <XAxis
                      dataKey="day"
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                      dy={10}
                    />
                    <YAxis
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                      allowDecimals={false}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "var(--popover)",
                        border: "1px solid var(--border)",
                        borderRadius: 10,
                        color: "var(--popover-foreground)",
                        fontSize: 12,
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="incoming"
                      name="Incoming"
                      stroke="#6554f5"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: "var(--card)", strokeWidth: 2 }}
                      activeDot={{ r: 5 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="resolved"
                      name="Resolved"
                      stroke="#16b86a"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: "var(--card)", strokeWidth: 2 }}
                      activeDot={{ r: 5 }}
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

          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div className="mb-4 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-[15px] font-semibold">Recent tickets</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Latest customer support requests · live
                </p>
              </div>
              <Button asChild variant="outline" size="sm">
                <Link href="/inbox">
                  View all <ChevronRight />
                </Link>
              </Button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] text-left text-sm">
                <thead>
                  <tr className="border-y bg-muted/50 text-xs text-muted-foreground">
                    <th className="px-3 py-2.5 font-medium">Customer</th>
                    <th className="px-3 py-2.5 font-medium">Subject</th>
                    <th className="px-3 py-2.5 font-medium">Priority</th>
                    <th className="px-3 py-2.5 font-medium">Status</th>
                    <th className="px-3 py-2.5 font-medium">Updated</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {tickets.map((ticket) => {
                    const customer = displayName(ticket.customer_email);
                    return (
                      <tr
                        key={ticket.id}
                        className="transition-colors hover:bg-muted/40"
                      >
                        <td className="whitespace-nowrap px-3 py-3">
                          <div className="flex items-center gap-2.5">
                            <Avatar className="size-7">
                              <AvatarFallback className="bg-primary/10 text-[10px] font-medium text-primary">
                                {initials(customer)}
                              </AvatarFallback>
                            </Avatar>
                            <span className="font-medium">{customer}</span>
                          </div>
                        </td>
                        <td className="max-w-[260px] px-3 py-3">
                          <Link
                            href={`/inbox/${ticket.id}`}
                            className="block truncate hover:text-primary"
                          >
                            {ticket.subject}
                          </Link>
                          <span className="text-[11px] text-muted-foreground">
                            {ticket.category || "Uncategorized"} ·{" "}
                            {ticket.source}
                          </span>
                        </td>
                        <td
                          className={`whitespace-nowrap px-3 py-3 text-xs font-medium ${priorityClass(ticket.priority)}`}
                        >
                          {humanize(ticket.priority)}
                        </td>
                        <td className="whitespace-nowrap px-3 py-3">
                          <span
                            className={`rounded-md px-2 py-1 text-[11px] font-medium ${statusClass(ticket.status)}`}
                          >
                            {humanize(ticket.status)}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-3 py-3 text-xs text-muted-foreground">
                          {relativeTime(ticket.updated_at)}
                        </td>
                      </tr>
                    );
                  })}
                  {!loading && tickets.length === 0 && (
                    <tr>
                      <td
                        colSpan={5}
                        className="px-3 py-10 text-center text-sm text-muted-foreground"
                      >
                        No tickets found yet.
                      </td>
                    </tr>
                  )}
                  {loading && tickets.length === 0 && (
                    <tr>
                      <td
                        colSpan={5}
                        className="px-3 py-10 text-center text-sm text-muted-foreground"
                      >
                        Loading recent tickets…
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <div className="space-y-5">
          <section className="overflow-hidden rounded-xl border bg-card shadow-sm">
            <div className="bg-gradient-to-r from-[#5746ef] to-[#8175ff] px-5 py-4 text-white">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="size-4" />
                  <h2 className="text-[15px] font-semibold">AI activity</h2>
                </div>
                <Button
                  asChild
                  variant="secondary"
                  size="sm"
                  className="h-7 bg-white/15 text-white hover:bg-white/25"
                >
                  <Link href="/automations">
                    View all <ChevronRight />
                  </Link>
                </Button>
              </div>
              <p className="mt-1 text-xs text-white/75">
                Recent processing events · live
              </p>
            </div>
            <div className="divide-y px-4">
              {activity.map((event) => (
                <div key={event.id} className="flex gap-3 py-4">
                  <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary/10 text-primary">
                    <Sparkles className="size-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-medium">{event.title}</p>
                      <span className="shrink-0 text-[11px] text-muted-foreground">
                        {relativeTime(event.occurred_at)}
                      </span>
                    </div>
                    <p className="mt-1 truncate text-xs text-muted-foreground">
                      {event.detail}
                    </p>
                    <span
                      className={`mt-2 inline-flex rounded-md px-2 py-0.5 text-[10px] font-medium ${statusClass(event.status)}`}
                    >
                      {humanize(event.status)}
                    </span>
                  </div>
                </div>
              ))}
              {!loading && activity.length === 0 && (
                <div className="py-9 text-center">
                  <Sparkles className="mx-auto size-5 text-muted-foreground/60" />
                  <p className="mt-2 text-sm font-medium">No AI activity yet</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Ticket processing events will appear here.
                  </p>
                </div>
              )}
              {loading && activity.length === 0 && (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  Loading activity…
                </p>
              )}
            </div>
          </section>

          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div className="mb-5">
              <h2 className="text-[15px] font-semibold">Tickets by category</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Distribution of currently open support tickets
              </p>
            </div>
            <div className="space-y-4">
              {(summary?.tickets_by_category ?? []).map((category, index) => (
                <div
                  key={category.category}
                  className="grid grid-cols-[100px_minmax(0,1fr)_32px] items-center gap-2.5 text-xs"
                >
                  <span className="truncate">
                    {humanize(category.category)}
                  </span>
                  <span className="h-2 overflow-hidden rounded-full bg-muted">
                    <span
                      className="block h-full rounded-full"
                      style={{
                        width: `${(category.count / maxCategory) * 100}%`,
                        backgroundColor:
                          categoryColors[index % categoryColors.length],
                      }}
                    />
                  </span>
                  <span className="text-right font-medium tabular-nums">
                    {category.count}
                  </span>
                </div>
              ))}
              {!loading && !summary?.tickets_by_category.length && (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No open tickets to categorize.
                </p>
              )}
            </div>
          </section>

          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div>
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[15px] font-semibold">
                  Customer satisfaction
                </h2>
                <span className="rounded-md bg-amber-500/10 px-2 py-1 text-[10px] font-medium text-amber-600 dark:text-amber-400">
                  Demo data
                </span>
              </div>
              <p className="mt-1 text-sm text-muted-foreground">
                Illustrative feedback metrics · Not connected to live data
              </p>
            </div>

            <div className="mt-5 flex items-center justify-around gap-4 opacity-70">
              <div
                className="grid size-32 shrink-0 place-items-center rounded-full"
                style={{
                  background:
                    "conic-gradient(#16b86a 0deg 338deg, var(--muted) 338deg 360deg)",
                }}
              >
                <div className="grid size-[108px] place-items-center rounded-full bg-card">
                  <span className="text-2xl font-semibold">94%</span>
                </div>
              </div>

              <div className="space-y-3 text-xs">
                <p className="flex items-center justify-between gap-6">
                  <span>😊 Happy</span>
                  <strong>218</strong>
                </p>
                <p className="flex items-center justify-between gap-6">
                  <span>😐 Neutral</span>
                  <strong>12</strong>
                </p>
                <p className="flex items-center justify-between gap-6">
                  <span>🙁 Unhappy</span>
                  <strong>8</strong>
                </p>
              </div>
            </div>

            <p className="mt-4 text-center text-xs text-muted-foreground">
              Customer feedback tracking is not implemented yet.
            </p>
          </section>
        </div>
      </div>
      {/* <p className="text-center text-[11px] text-muted-foreground">
        Analytics refresh every 5 minutes. Recent tickets and AI activity are
        fetched live.
      </p> */}
    </div>
  );
}
