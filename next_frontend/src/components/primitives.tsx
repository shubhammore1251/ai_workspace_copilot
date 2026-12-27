import type { ReactNode } from "react";
import {
  AlertTriangle,
  FlaskConical,
  Inbox as InboxIcon,
  Loader2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import type { Priority, TicketStatus } from "@/lib/mock-data";

export type Tone = "success" | "warning" | "danger" | "info" | "ai" | "neutral";

const toneClass: Record<Tone, string> = {
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
  info: "bg-info-soft text-primary",
  ai: "bg-ai-soft text-ai",
  neutral: "bg-muted text-muted-foreground",
};

export function Pill({
  tone = "neutral",
  children,
  className,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium",
        toneClass[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export const statusTone: Record<TicketStatus, Tone> = {
  Open: "info",
  "Awaiting review": "warning",
  Escalated: "ai",
  Resolved: "success",
  Rejected: "danger",
  "Approved for manual send": "success",
  "Awaiting customer": "info",
  Spam: "neutral",
  "Possible duplicate": "warning",
};

const priorityClasses: Record<Priority, string> = {
  Urgent: "bg-red-100 text-red-800 dark:bg-red-950/40 dark:text-red-300",
  High: "bg-orange-100 text-orange-800 dark:bg-orange-950/40 dark:text-orange-300",
  Medium:
    "bg-yellow-100 text-yellow-800 dark:bg-yellow-950/40 dark:text-yellow-300",
  Low: "bg-orange-50 text-orange-700 dark:bg-orange-950/25 dark:text-orange-300",
};

export function StatusBadge({ status }: { status: TicketStatus }) {
  return <Pill tone={statusTone[status]}>{status}</Pill>;
}

export function PriorityBadge({ priority }: { priority: Priority }) {
  return (
    <Pill className={priorityClasses[priority]}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {priority}
    </Pill>
  );
}

export function DemoBadge({ className }: { className?: string }) {
  return (
    <span
      title="Mock values for the prototype — not real performance data"
      className={cn(
        "inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full border border-dashed px-2 py-0.5 text-[11px] font-medium text-muted-foreground",
        className,
      )}
    >
      <FlaskConical className="h-3 w-3" /> Demo data
    </span>
  );
}

export function Panel({
  title,
  description,
  action,
  children,
  className,
  bodyClassName,
}: {
  title?: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section
      className={cn(
        "rounded-2xl border bg-card text-card-foreground shadow-card",
        className,
      )}
    >
      {(title || action) && (
        <header className="flex items-start justify-between gap-3 px-5 pt-5">
          <div className="min-w-0">
            {title && <h2 className="text-[15px] font-semibold">{title}</h2>}
            {description && (
              <p className="mt-0.5 text-sm text-muted-foreground">
                {description}
              </p>
            )}
          </div>
          {action && (
            <div className="flex shrink-0 items-center gap-2">{action}</div>
          )}
        </header>
      )}
      <div className={cn("p-5", bodyClassName)}>{children}</div>
    </section>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && (
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        )}
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
      )}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed px-6 py-10 text-center">
      <div className="mb-3 grid h-10 w-10 place-items-center rounded-full bg-muted text-muted-foreground">
        {icon ?? <InboxIcon className="h-5 w-5" />}
      </div>
      <p className="text-sm font-medium">{title}</p>
      {description && (
        <p className="mt-1 max-w-sm text-sm text-muted-foreground">
          {description}
        </p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center rounded-xl border border-destructive/30 bg-danger-soft px-6 py-8 text-center"
    >
      <AlertTriangle className="mb-2 h-5 w-5 text-danger" />
      <p className="text-sm font-medium text-danger">{message}</p>
      {onRetry && (
        <Button variant="outline" size="sm" className="mt-3" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

export function LoadingRows({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-11 animate-pulse rounded-lg bg-muted" />
      ))}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin", className)} />;
}

export function PrototypeNote({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-2 rounded-xl border border-dashed bg-muted/50 px-3 py-2 text-xs text-muted-foreground">
      <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <span>{children}</span>
    </div>
  );
}
