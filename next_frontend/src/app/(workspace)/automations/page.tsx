"use client";

import { useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CircleDashed,
  CircleSlash,
  Clock,
  Plus,
  XCircle,
} from "lucide-react";

import { workflowRuns } from "@/lib/mock-data";
import {
  DemoBadge,
  PageHeader,
  Panel,
} from "@/components/primitives";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const stages = [
  "Ticket received",
  "Triage",
  "Knowledge retrieval",
  "Draft generation",
  "Human review",
  "Outcome recorded",
];

const stepMeta = {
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
  awaiting: {
    icon: Clock,
    label: "Awaiting review",
    iconClass: "text-amber-600",
    badgeClass: "bg-amber-100 text-amber-700",
  },
  pending: {
    icon: CircleDashed,
    label: "Pending",
    iconClass: "text-slate-500",
    badgeClass: "bg-slate-100 text-slate-600",
  },
} as const;

function StatusBadge({
  children,
  className,
}: {
  children: React.ReactNode;
  className: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        className,
      )}
    >
      {children}
    </span>
  );
}

export default function AutomationsPage() {
  const [open, setOpen] = useState<string | null>(
    workflowRuns[0]?.id ?? null,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Automations"
        description="Monitor the support-resolution workflow for each incoming ticket."
        actions={
          <Tooltip>
            <TooltipTrigger asChild>
              <span>
                <Button disabled>
                  <Plus /> Create rule
                </Button>
              </span>
            </TooltipTrigger>
            <TooltipContent>
              Configurable rules are planned — not yet available
            </TooltipContent>
          </Tooltip>
        }
      />

      <Panel title="Workflow stages">
        <ol className="flex flex-wrap items-center gap-2 text-sm">
          {stages.map((stage, index) => (
            <li key={stage} className="flex items-center gap-2">
              <span className="rounded-lg border bg-surface/60 px-3 py-1.5 font-medium">
                {stage}
              </span>

              {index < stages.length - 1 && (
                <ArrowRight className="h-4 w-4 text-muted-foreground" />
              )}
            </li>
          ))}
        </ol>
      </Panel>

      <Panel
        title="Recent workflow runs"
        action={<DemoBadge />}
        bodyClassName="p-3 sm:p-5"
      >
        <ul className="space-y-3">
          {workflowRuns.map((run) => {
            const isOpen = open === run.id;
            const awaiting = run.steps.some(
              (step) => step.status === "awaiting",
            );
            const failed = run.steps.some(
              (step) => step.status === "failed",
            );

            const runStatus = awaiting
              ? stepMeta.awaiting
              : failed
                ? stepMeta.failed
                : stepMeta.completed;

            return (
              <li key={run.id} className="rounded-xl border">
                <button
                  type="button"
                  className="flex w-full items-center gap-3 px-4 py-3 text-left"
                  aria-expanded={isOpen}
                  onClick={() => setOpen(isOpen ? null : run.id)}
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {run.ticket}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {run.id} · started {run.started}
                    </p>
                  </div>

                  <div className="hidden gap-1 sm:flex">
                    {run.steps.map((step) => {
                      const Meta = stepMeta[step.status];

                      return (
                        <Meta.icon
                          key={step.name}
                          className={cn("h-4 w-4", Meta.iconClass)}
                        />
                      );
                    })}
                  </div>

                  <StatusBadge className={runStatus.badgeClass}>
                    {awaiting
                      ? "Awaiting review"
                      : failed
                        ? "Completed with failure"
                        : "Completed"}
                  </StatusBadge>

                  <ChevronDown
                    className={cn(
                      "h-4 w-4 shrink-0 text-muted-foreground transition-transform",
                      isOpen && "rotate-180",
                    )}
                  />
                </button>

                {isOpen && (
                  <ol className="border-t px-4 py-4">
                    {run.steps.map((step, index) => {
                      const Meta = stepMeta[step.status];

                      return (
                        <li
                          key={step.name}
                          className="relative flex gap-3 pb-4 last:pb-0"
                        >
                          {index < run.steps.length - 1 && (
                            <span className="absolute left-[9px] top-6 h-full w-px bg-border" />
                          )}

                          <Meta.icon
                            className={cn(
                              "relative z-10 mt-0.5 h-5 w-5 shrink-0 bg-card",
                              Meta.iconClass,
                            )}
                          />

                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="text-sm font-medium">
                                {step.name}
                              </p>

                              <StatusBadge className={Meta.badgeClass}>
                                {Meta.label}
                              </StatusBadge>

                              <span className="ml-auto font-mono text-xs text-muted-foreground">
                                {step.time}
                              </span>
                            </div>

                            <p className="mt-0.5 text-sm text-muted-foreground">
                              {step.detail}
                            </p>
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                )}
              </li>
            );
          })}
        </ul>
      </Panel>
    </div>
  );
}