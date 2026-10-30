
"use client";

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
  categories,
  latency,
  priorities,
  reviewOutcomes,
  volume,
} from "@/lib/mock-data";

import {
  DemoBadge,
  PageHeader,
  Panel,
  PrototypeNote,
} from "@/components/primitives";

import { ChartTooltip } from "@/components/ChartTooltip";

// Centralized chart palette
const COLORS = {
  primary: "#5340FE",
  secondary: "#8B7CFF",
  tertiary: "#20B8A5",
  warning: "#F5A623",
  danger: "#EF5B6C",
  neutral: "#94A3B8",
};

const categoryColors = [
  COLORS.primary,
  COLORS.tertiary,
  COLORS.secondary,
  COLORS.warning,
  COLORS.danger,
  COLORS.neutral,
];

const outcomeColors: Record<string, string> = {
  Accepted: COLORS.tertiary,
  Edited: COLORS.primary,
  Rejected: COLORS.danger,
  Escalated: COLORS.warning,
};

const priorityColors: Record<string, string> = {
  Urgent: COLORS.danger,
  High: COLORS.warning,
  Medium: COLORS.primary,
  Low: COLORS.tertiary,
};

const latencyColors = [
  COLORS.primary,
  COLORS.tertiary,
  COLORS.secondary,
];

const axis = {
  tickLine: false,
  axisLine: false,
  tick: {
    fill: "var(--muted-foreground)",
    fontSize: 12,
  },
} as const;

const total = reviewOutcomes.reduce(
  (sum, outcome) => sum + outcome.value,
  0,
);

export default function AnalyticsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Analytics"
        description="Workflow measurements will be supplied by the backend where supported."
        actions={<DemoBadge />}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Panel
          title="Incoming vs resolved"
          description="Last 7 days"
          action={<DemoBadge />}
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={volume} margin={{ left: -18, right: 8 }}>
                <CartesianGrid
                  vertical={false}
                  strokeDasharray="4 4"
                  stroke="var(--border)"
                />
                <XAxis dataKey="day" {...axis} />
                <YAxis {...axis} />
                <Tooltip content={<ChartTooltip />} />
                <Line
                  dataKey="incoming"
                  name="Incoming"
                  stroke={COLORS.primary}
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: COLORS.primary }}
                  activeDot={{ r: 5 }}
                  isAnimationActive={false}
                />
                <Line
                  dataKey="resolved"
                  name="Resolved"
                  stroke={COLORS.tertiary}
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: COLORS.tertiary }}
                  activeDot={{ r: 5 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Human-review outcomes"
          description="Draft acceptance, editing, rejection, and escalation rates"
          action={<DemoBadge />}
        >
          <div className="grid items-center gap-4 sm:grid-cols-2">
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={reviewOutcomes}
                    dataKey="value"
                    innerRadius={60}
                    outerRadius={85}
                    paddingAngle={2}
                    stroke="none"
                  >
                    {reviewOutcomes.map((outcome) => (
                      <Cell
                        key={outcome.name}
                        fill={
                          outcomeColors[outcome.name] ?? COLORS.neutral
                        }
                      />
                    ))}
                  </Pie>
                  <Tooltip content={<ChartTooltip />} />
                </PieChart>
              </ResponsiveContainer>
            </div>

            <ul className="space-y-3 text-sm">
              {reviewOutcomes.map((outcome) => {
                const color =
                  outcomeColors[outcome.name] ?? COLORS.neutral;

                return (
                  <li
                    key={outcome.name}
                    className="flex items-center gap-2"
                  >
                    <span
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: color }}
                    />
                    <span className="flex-1">{outcome.name}</span>
                    <span className="font-semibold tabular-nums">
                      {total > 0
                        ? `${Math.round((outcome.value / total) * 100)}%`
                        : "0%"}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        </Panel>

        <Panel
          title="Category distribution"
          action={<DemoBadge />}
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={categories}
                layout="vertical"
                margin={{ left: 20 }}
              >
                <XAxis type="number" hide />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={100}
                  {...axis}
                />
                <Tooltip
                  content={<ChartTooltip />}
                  cursor={{ fill: "var(--muted)" }}
                />
                <Bar
                  dataKey="count"
                  radius={[0, 6, 6, 0]}
                >
                  {categories.map((category, index) => (
                    <Cell
                      key={category.name}
                      fill={categoryColors[index % categoryColors.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Priority distribution"
          action={<DemoBadge />}
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={priorities} margin={{ left: -18 }}>
                <CartesianGrid
                  vertical={false}
                  strokeDasharray="4 4"
                  stroke="var(--border)"
                />
                <XAxis dataKey="name" {...axis} />
                <YAxis {...axis} />
                <Tooltip
                  content={<ChartTooltip />}
                  cursor={{ fill: "var(--muted)" }}
                />
                <Bar
                  dataKey="count"
                  radius={[6, 6, 0, 0]}
                >
                  {priorities.map((priority) => (
                    <Cell
                      key={priority.name}
                      fill={
                        priorityColors[priority.name] ?? COLORS.neutral
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Processing latency"
          description="Median per workflow stage (ms)"
          action={<DemoBadge />}
        >
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={latency} margin={{ left: -6 }}>
                <CartesianGrid
                  vertical={false}
                  strokeDasharray="4 4"
                  stroke="var(--border)"
                />
                <XAxis dataKey="stage" {...axis} />
                <YAxis {...axis} />
                <Tooltip
                  content={<ChartTooltip />}
                  cursor={{ fill: "var(--muted)" }}
                />
                <Bar
                  dataKey="ms"
                  radius={[6, 6, 0, 0]}
                >
                  {latency.map((item, index) => (
                    <Cell
                      key={item.stage}
                      fill={latencyColors[index % latencyColors.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Retrieval quality"
          description="Shown once the backend reports retrieval measurements"
        >
          <div className="flex h-56 items-center justify-center rounded-xl border border-dashed text-center text-sm text-muted-foreground">
            No retrieval-quality measurements available yet.
          </div>
        </Panel>
      </div>

      <PrototypeNote>
        All charts use mock values. No accuracy, time-saved, or satisfaction
        figures are shown because none have been measured.
      </PrototypeNote>
    </div>
  );
}
