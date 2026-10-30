"use client";

import Link from "next/link";
import {
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  ChevronRight,
  Clock3,
  Inbox,
  MessageCircle,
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

const metrics = [
  {
    label: "Open tickets",
    value: "128",
    delta: "+12%",
    positive: true,
    icon: Inbox,
  },
  {
    label: "Awaiting review",
    value: "24",
    delta: "-8%",
    positive: true,
    icon: Clock3,
  },
  {
    label: "Resolved today",
    value: "342",
    delta: "+18%",
    positive: true,
    icon: CheckCircle2,
  },
  {
    label: "Avg. draft time",
    value: "38s",
    delta: "-6%",
    positive: true,
    icon: Timer,
  },
];

const volume = [
  { day: "Mon", incoming: 210, resolved: 95 },
  { day: "Tue", incoming: 320, resolved: 235 },
  { day: "Wed", incoming: 290, resolved: 325 },
  { day: "Thu", incoming: 460, resolved: 335 },
  { day: "Fri", incoming: 455, resolved: 330 },
  { day: "Sat", incoming: 180, resolved: 105 },
  { day: "Sun", incoming: 125, resolved: 75 },
];

const categories = [
  { name: "Reporting", count: 128, color: "#6554f5" },
  { name: "Billing", count: 86, color: "#2693e8" },
  { name: "Data sync", count: 64, color: "#16b86a" },
  { name: "Account access", count: 52, color: "#f59e0b" },
  { name: "Integrations", count: 41, color: "#36b7d9" },
  { name: "General", count: 28, color: "#d64ac8" },
];

const recentTickets = [
  {
    id: "TCK-1042",
    customer: "Daniel Okafor",
    initials: "DO",
    subject: "Unable to export my monthly report",
    category: "Reporting",
    status: "Awaiting review",
    priority: "Urgent",
    time: "4m ago",
  },
  {
    id: "TCK-1041",
    customer: "Priya Raman",
    initials: "PR",
    subject: "Invoice shows the wrong company address",
    category: "Billing",
    status: "Open",
    priority: "Medium",
    time: "18m ago",
  },
  {
    id: "TCK-1040",
    customer: "Marco Silva",
    initials: "MS",
    subject: "Dashboard data has not updated today",
    category: "Data sync",
    status: "Escalated",
    priority: "High",
    time: "42m ago",
  },
  {
    id: "TCK-1039",
    customer: "Aisha Bello",
    initials: "AB",
    subject: "Unable to reset my password",
    category: "Account access",
    status: "Resolved",
    priority: "Low",
    time: "1h ago",
  },
];

const activity = [
  {
    title: "Ticket triage completed",
    detail: "TCK-1042 · Reporting · Urgent",
    time: "4m ago",
    icon: Sparkles,
  },
  {
    title: "Knowledge sources retrieved",
    detail: "3 relevant passages found",
    time: "3m ago",
    icon: Inbox,
  },
  {
    title: "Response draft prepared",
    detail: "Waiting for operator review",
    time: "3m ago",
    icon: MessageCircle,
  },
];

function greeting() {
  const hour = new Date().getHours();
  return hour < 12
    ? "Good morning"
    : hour < 18
      ? "Good afternoon"
      : "Good evening";
}

function statusClass(status: string) {
  if (status === "Resolved")
    return "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400";
  if (status === "Awaiting review")
    return "bg-amber-500/10 text-amber-700 dark:text-amber-400";
  if (status === "Escalated")
    return "bg-violet-500/10 text-violet-600 dark:text-violet-400";
  return "bg-blue-500/10 text-blue-600 dark:text-blue-400";
}

function priorityClass(priority: string) {
  if (priority === "Urgent") return "text-red-600 dark:text-red-400";
  if (priority === "High") return "text-amber-600 dark:text-amber-400";
  if (priority === "Medium") return "text-blue-600 dark:text-blue-400";
  return "text-muted-foreground";
}

export default function DashboardPage() {
  const maxCategory = Math.max(...categories.map((item) => item.count));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <p className="mb-1 text-sm font-medium text-primary">
            Friday, October 30, 2026
          </p>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-[28px]">
            {greeting()}, Maya
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Here’s what’s happening with your support team today.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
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

      <section
        aria-label="Support metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-4"
      >
        {metrics.map((metric) => {
          const Icon = metric.icon;
          return (
            <article
              key={metric.label}
              className="rounded-xl border bg-card p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm text-muted-foreground">{metric.label}</p>
                <span className="grid size-9 place-items-center rounded-full bg-primary/8 text-primary">
                  <Icon className="size-[17px]" />
                </span>
              </div>
              <p className="mt-2 text-[30px] font-semibold leading-none tracking-tight tabular-nums">
                {metric.value}
              </p>
              <div className="mt-4 flex items-center gap-2 text-xs">
                <span className="inline-flex items-center gap-0.5 rounded-md bg-emerald-500/10 px-1.5 py-1 font-semibold text-emerald-600 dark:text-emerald-400">
                  {metric.positive ? (
                    <ArrowUpRight className="size-3" />
                  ) : (
                    <ArrowDownRight className="size-3" />
                  )}
                  {metric.delta}
                </span>
                <span className="text-muted-foreground">vs. yesterday</span>
              </div>
            </article>
          );
        })}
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
                Last 7 days{" "}
                <ChevronRight className="ml-1 inline size-3 -rotate-90" />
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
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={volume}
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
            </div>
          </section>

          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div className="mb-4 flex items-start justify-between gap-3">
              <div>
                <h2 className="text-[15px] font-semibold">Recent tickets</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Latest customer support requests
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
                    <th className="px-3 py-2.5 font-medium">Received</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {recentTickets.map((ticket) => (
                    <tr
                      key={ticket.id}
                      className="transition-colors hover:bg-muted/40"
                    >
                      <td className="whitespace-nowrap px-3 py-3">
                        <div className="flex items-center gap-2.5">
                          <Avatar className="size-7">
                            <AvatarFallback className="bg-primary/10 text-[10px] font-medium text-primary">
                              {ticket.initials}
                            </AvatarFallback>
                          </Avatar>
                          <span className="font-medium">{ticket.customer}</span>
                        </div>
                      </td>
                      <td className="max-w-[240px] px-3 py-3">
                        <Link
                          href={`/inbox/${ticket.id}`}
                          className="block truncate hover:text-primary"
                        >
                          {ticket.subject}
                        </Link>
                        <span className="text-[11px] text-muted-foreground">
                          {ticket.id} · {ticket.category}
                        </span>
                      </td>
                      <td
                        className={`whitespace-nowrap px-3 py-3 text-xs font-medium ${priorityClass(ticket.priority)}`}
                      >
                        {ticket.priority}
                      </td>
                      <td className="whitespace-nowrap px-3 py-3">
                        <span
                          className={`rounded-md px-2 py-1 text-[11px] font-medium ${statusClass(ticket.status)}`}
                        >
                          {ticket.status}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-xs text-muted-foreground">
                        {ticket.time}
                      </td>
                    </tr>
                  ))}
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
                Recent ticket processing events
              </p>
            </div>
            <div className="divide-y px-4">
              {activity.map((event) => {
                const Icon = event.icon;
                return (
                  <div key={event.title} className="flex gap-3 py-4">
                    <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary/10 text-primary">
                      <Icon className="size-4" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-medium">{event.title}</p>
                        <span className="shrink-0 text-[11px] text-muted-foreground">
                          {event.time}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {event.detail}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div className="mb-5">
              <h2 className="text-[15px] font-semibold">Tickets by category</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Distribution of open support tickets
              </p>
            </div>
            <div className="space-y-4">
              {categories.map((category) => (
                <div
                  key={category.name}
                  className="grid grid-cols-[100px_minmax(0,1fr)_32px] items-center gap-2.5 text-xs"
                >
                  <span className="truncate">{category.name}</span>
                  <span className="h-2 overflow-hidden rounded-full bg-muted">
                    <span
                      className="block h-full rounded-full"
                      style={{
                        width: `${(category.count / maxCategory) * 100}%`,
                        backgroundColor: category.color,
                      }}
                    />
                  </span>
                  <span className="text-right font-medium tabular-nums">
                    {category.count}
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl border bg-card p-5 shadow-sm">
            <div>
              <h2 className="text-[15px] font-semibold">
                Customer satisfaction
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Based on this week’s feedback
              </p>
            </div>
            <div className="mt-5 flex items-center justify-around gap-4">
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
            <p className="mt-4 flex items-center gap-1.5 text-xs text-emerald-600 dark:text-emerald-400">
              <TrendingUp className="size-3.5" /> 4.2% higher than last week
            </p>
          </section>
        </div>
      </div>
      <p className="text-center text-[11px] text-muted-foreground">
        Dashboard metrics are illustrative demo data and are not connected to
        live workspace records.
      </p>
    </div>
  );
}
