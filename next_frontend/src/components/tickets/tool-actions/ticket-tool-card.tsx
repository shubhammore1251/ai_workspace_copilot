import type { ReactNode } from "react";
import {
  CheckCircle2,
  ChevronDown,
  Clock3,
  Hash,
  Mail,
  Workflow,
} from "lucide-react";
import { useState } from "react";

type Provider = "Gmail" | "Slack" | "HubSpot" | "Tool";

type Props = {
  provider: Provider;
  title: string;
  status?:
    | "sent"
    | "posted"
    | "created"
    | "updated"
    | "added"
    | "read"
    | "submitted"
    | "failed"
    | "pending";
  meta?: string;
  children?: ReactNode;
  compact?: boolean;
  expandable?: boolean;
  preview?: string;
};

const providerIcon = {
  Gmail: Mail,
  Slack: Hash,
  HubSpot: Workflow,
  Tool: Clock3,
};

/**
 * Shared visual language for every provider operation.
 * The same card is used for the submitted payload and the agent's result.
 */
export function TicketToolCard({
  provider,
  title,
  status,
  meta,
  children,
  compact = false,
  expandable = false,
  preview,
}: Props) {
  const [expanded, setExpanded] = useState(false);
  const handleToggleExpanded = () => setExpanded((value) => !value);
  const Icon = providerIcon[provider];
  const successful = ["sent", "posted", "created", "updated", "added"].includes(
    status || "",
  );
  const statusLabel = status
    ? status === "read"
      ? meta || "Results"
      : status.charAt(0).toUpperCase() + status.slice(1)
    : null;

  return (
    <article className="w-full min-w-0 overflow-hidden rounded-2xl border border-border/80 bg-card text-card-foreground shadow-sm">
      <header className="flex min-w-0 items-center gap-3 border-b border-border/70 px-3.5 py-3">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">
            {provider} · {title}
          </p>
          {meta && status !== "read" && (
            <p className="mt-0.5 truncate text-xs text-muted-foreground">
              {meta}
            </p>
          )}
        </div>
        {statusLabel && (
          <span
            className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold ${
              successful
                ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                : status === "failed"
                  ? "bg-destructive/10 text-destructive"
                  : "bg-muted text-muted-foreground"
            }`}
          >
            {successful && <CheckCircle2 className="h-3 w-3" />}
            {statusLabel}
          </span>
        )}
      </header>
      {expandable && children && (
        <div className="px-3.5 pb-3">
          {preview && (
            <p className="line-clamp-2 text-xs leading-5 text-muted-foreground">
              {preview}
            </p>
          )}
          <button
            type="button"
            onClick={handleToggleExpanded}
            aria-expanded={expanded}
            className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            {expanded ? "Hide details" : "View details"}
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform ${expanded ? "rotate-180" : ""}`}
            />
          </button>
          {expanded && (
            <div className="mt-3 border-t border-border/70 pt-3">
              {children}
            </div>
          )}
        </div>
      )}
      {!expandable && children && (
        <div className={compact ? "px-3.5 py-3" : "px-3.5 py-3.5"}>
          {children}
        </div>
      )}
    </article>
  );
}
