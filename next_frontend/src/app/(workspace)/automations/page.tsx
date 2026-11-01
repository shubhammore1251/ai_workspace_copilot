"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CircleDashed,
  CircleSlash,
  Clock,
  RefreshCw,
  XCircle,
} from "lucide-react";
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
} from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  automationsApi,
  type WorkflowRun,
  type WorkflowStage,
} from "@/lib/api/services/automations";

const stageOrder = [
  ["ticket_received", "Ticket received"],
  ["triage", "Triage"],
  ["knowledge_retrieval", "Knowledge retrieval"],
  ["draft_generation", "Draft generation"],
  ["human_review", "Human review"],
  ["outcome_recorded", "Outcome recorded"],
] as const;

const meta = {
  completed: {
    icon: CheckCircle2,
    label: "Completed",
    iconClass: "text-emerald-600",
    badgeClass: "bg-emerald-100 text-emerald-700",
  },
  failed: {
    icon: XCircle,
    label: "Failed",
    iconClass: "text-red-600",
    badgeClass: "bg-red-100 text-red-700",
  },
  skipped: {
    icon: CircleSlash,
    label: "Skipped",
    iconClass: "text-slate-500",
    badgeClass: "bg-slate-100 text-slate-600",
  },
  awaiting_review: {
    icon: Clock,
    label: "Awaiting review",
    iconClass: "text-amber-600",
    badgeClass: "bg-amber-100 text-amber-700",
  },
  running: {
    icon: Clock,
    label: "Running",
    iconClass: "text-blue-600",
    badgeClass: "bg-blue-100 text-blue-700",
  },
  pending: {
    icon: CircleDashed,
    label: "Pending",
    iconClass: "text-slate-500",
    badgeClass: "bg-slate-100 text-slate-600",
  },
} as const;

function stageMeta(status: string) {
  return meta[status as keyof typeof meta] || meta.pending;
}
function dateTime(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString() : "—";
}
function runLabel(run: WorkflowRun) {
  if (run.status === "failed" || run.stages.some((s) => s.status === "failed"))
    return "Completed with failure";
  if (
    run.status === "awaiting_review" ||
    run.stages.some((s) => s.status === "awaiting_review")
  )
    return "Awaiting review";
  if (run.status === "queued") return "Queued";
  if (run.status === "running") return "Running";
  return run.status.replaceAll("_", " ");
}
function Badge({
  children,
  className,
}: {
  children: React.ReactNode;
  className: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium",
        className,
      )}
    >
      {children}
    </span>
  );
}

export default function AutomationsPage() {
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [total, setTotal] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await automationsApi.runs({ limit: 50, offset: 0 });
      setRuns(response.items);
      setTotal(response.total);
      setOpen((current) =>
        current && response.items.some((r) => r.id === current)
          ? current
          : (response.items[0]?.id ?? null),
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load workflow runs.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRuns();
  }, [loadRuns]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Automations"
        description="Monitor the support-resolution workflow for each incoming ticket."
      />
      <Panel title="Workflow stages">
        <ol className="flex flex-wrap items-center gap-2 text-sm">
          {stageOrder.map(([key, name], index) => (
            <li key={key} className="flex items-center gap-2">
              <span className="rounded-lg border bg-surface/60 px-3 py-1.5 font-medium">
                {name}
              </span>
              {index < stageOrder.length - 1 && (
                <ArrowRight className="h-4 w-4 text-muted-foreground" />
              )}
            </li>
          ))}
        </ol>
      </Panel>
      <Panel
        title="Recent workflow runs"
        action={
          <span className="text-xs text-muted-foreground">{total} runs</span>
        }
        bodyClassName="p-3 sm:p-5"
      >
        {loading ? (
          <div className="p-6 text-sm text-muted-foreground">
            Loading workflow runs…
          </div>
        ) : error ? (
          <div className="p-4">
            <ErrorState message={error} onRetry={() => void loadRuns()} />
          </div>
        ) : runs.length === 0 ? (
          <EmptyState
            title="No workflow runs yet"
            description="Runs will appear here when support tickets enter the resolution workflow."
          />
        ) : (
          <ul className="space-y-3">
            {runs.map((run) => {
              const expanded = open === run.id;
              const failed =
                run.status === "failed" ||
                run.stages.some((s) => s.status === "failed");
              const awaiting =
                run.status === "awaiting_review" ||
                run.stages.some((s) => s.status === "awaiting_review");
              const badgeClass = failed
                ? meta.failed.badgeClass
                : awaiting
                  ? meta.awaiting_review.badgeClass
                  : run.status === "completed"
                    ? meta.completed.badgeClass
                    : meta.running.badgeClass;
              const stages: WorkflowStage[] = stageOrder.map(
                ([key, label]) =>
                  run.stages.find((stage) => stage.key === key) || {
                    key,
                    label,
                    status: "pending",
                    description: "Stage data has not been recorded.",
                  },
              );
              return (
                <li key={run.id} className="rounded-xl border">
                  <button
                    type="button"
                    className="flex w-full items-center gap-3 px-4 py-3 text-left"
                    aria-expanded={expanded}
                    onClick={() => setOpen(expanded ? null : run.id)}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">
                        {run.ticket_id.slice(0, 8)} · {run.ticket_subject}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Run {run.id.slice(0, 8)} · started{" "}
                        {dateTime(run.started_at || run.created_at)}
                      </p>
                    </div>
                    <div className="hidden gap-1 sm:flex">
                      {stages.map((stage) => {
                        const Icon = stageMeta(stage.status).icon;
                        return (
                          <Icon
                            key={stage.key}
                            className={cn(
                              "h-4 w-4",
                              stageMeta(stage.status).iconClass,
                            )}
                          />
                        );
                      })}
                    </div>
                    <Badge className={badgeClass}>{runLabel(run)}</Badge>
                    <ChevronDown
                      className={cn(
                        "h-4 w-4 shrink-0 text-muted-foreground transition-transform",
                        expanded && "rotate-180",
                      )}
                    />
                  </button>
                  {expanded && (
                    <div className="border-t px-4 py-4">
                      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                        <span>
                          {run.source} · {run.priority} ·{" "}
                          {run.category || "Uncategorized"}
                        </span>
                        <Link
                          className="font-medium text-primary hover:underline"
                          href={`/inbox/${encodeURIComponent(run.ticket_id)}`}
                        >
                          Open ticket <ArrowRight className="inline h-3 w-3" />
                        </Link>
                      </div>
                      <ol>
                        {stages.map((stage, index) => {
                          const info = stageMeta(stage.status);
                          const Icon = info.icon;
                          return (
                            <li
                              key={stage.key}
                              className="relative flex gap-3 pb-4 last:pb-0"
                            >
                              {index < stages.length - 1 && (
                                <span className="absolute left-[9px] top-6 h-full w-px bg-border" />
                              )}
                              <Icon
                                className={cn(
                                  "relative z-10 mt-0.5 h-5 w-5 shrink-0 bg-card",
                                  info.iconClass,
                                )}
                              />
                              <div className="min-w-0 flex-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <p className="text-sm font-medium">
                                    {stage.label}
                                  </p>
                                  <Badge className={info.badgeClass}>
                                    {info.label}
                                  </Badge>
                                  <span className="ml-auto font-mono text-xs text-muted-foreground">
                                    {dateTime(
                                      stage.completed_at || stage.started_at,
                                    )}
                                  </span>
                                </div>
                                {stage.description && (
                                  <p className="mt-0.5 text-sm text-muted-foreground">
                                    {stage.description}
                                  </p>
                                )}
                              </div>
                            </li>
                          );
                        })}
                      </ol>
                      {run.error_message && (
                        <p className="mt-4 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                          {run.error_message}
                        </p>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        <div className="mt-4 flex justify-end border-t pt-3">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadRuns()}
            disabled={loading}
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Refresh
          </Button>
        </div>
      </Panel>
    </div>
  );
}
