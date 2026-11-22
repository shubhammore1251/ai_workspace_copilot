"use client";

import Link from "next/link";
import { ChevronRight, Workflow } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { WorkflowRun } from "@/lib/api/services/automations";
import {
  getRunStatus,
  getStatus,
} from "@/lib/automations/automation-presentation-utils";
import { humanize, relativeTime } from "@/lib/dashboard/dashboard-utils";

type Props = {
  runs: WorkflowRun[];
  loading: boolean;
  error: string | null;
};

function WorkflowRunCard({ run }: { run: WorkflowRun }) {
  const status = getStatus(getRunStatus(run));
  const StatusIcon = status.icon;

  return (
    <Link
      href="/automations"
      className="group flex min-w-0 flex-col rounded-xl border border-border/70 bg-background/45 p-3.5 transition-all hover:border-violet-500/35 hover:bg-violet-500/[0.035] sm:p-4"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-violet-500/10 text-violet-500 dark:text-violet-300">
          <Workflow className="size-4" aria-hidden="true" />
        </span>
        <span
          className={`inline-flex max-w-full shrink-0 items-center gap-1.5 rounded-full border px-2 py-1 text-[10px] font-medium ${status.badgeClass}`}
        >
          <StatusIcon className="size-3" aria-hidden="true" />
          {status.label}
        </span>
      </div>

      <span className="line-clamp-2 min-h-10 text-[13px] font-semibold leading-5 text-foreground group-hover:text-primary">
        {run.ticket_subject || "Untitled ticket"}
      </span>

      <span className="mt-2 flex min-w-0 items-center justify-between gap-2 border-t border-border/60 pt-2.5 text-[11px] text-muted-foreground">
        <span className="truncate">
          {run.category ? humanize(run.category) : "Ticket workflow"}
        </span>
        <span className="shrink-0">
          {relativeTime(run.started_at || run.created_at)}
        </span>
      </span>
    </Link>
  );
}

export function WorkflowActivityCard({ runs, loading, error }: Props) {
  return (
    <section
      aria-labelledby="workflow-activity-heading"
      className="min-w-0 overflow-hidden rounded-2xl border border-violet-500/15 bg-card shadow-sm"
    >
      <div className="flex items-center justify-between gap-3 border-b border-border/70 bg-gradient-to-r from-violet-500/[0.10] via-violet-500/[0.035] to-transparent px-4 py-3.5 sm:px-5">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-violet-500/12 text-violet-600 dark:text-violet-300">
            <Workflow className="size-[18px]" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <h2
              id="workflow-activity-heading"
              className="text-sm font-semibold"
            >
              AI workflow activity
            </h2>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Latest ticket workflow executions
            </p>
          </div>
        </div>
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="h-8 shrink-0 px-2.5"
        >
          <Link href="/automations">
            View all <ChevronRight className="ml-1 size-3.5" />
          </Link>
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-2.5 p-3 sm:grid-cols-2 sm:p-4 xl:grid-cols-4">
        {runs.map((run) => (
          <WorkflowRunCard key={run.id} run={run} />
        ))}

        {!loading && runs.length === 0 && (
          <div className="col-span-full flex items-center gap-3 rounded-xl border border-dashed border-border/70 px-4 py-6">
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-muted text-muted-foreground">
              <Workflow className="size-4" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="text-sm font-medium">
                {error
                  ? "Workflow activity unavailable"
                  : "No workflow runs yet"}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {error || "Ticket workflow executions will appear here."}
              </p>
            </div>
          </div>
        )}

        {loading && runs.length === 0 && (
          <p className="col-span-full px-3 py-7 text-center text-sm text-muted-foreground">
            Loading workflow runs…
          </p>
        )}
      </div>
    </section>
  );
}
