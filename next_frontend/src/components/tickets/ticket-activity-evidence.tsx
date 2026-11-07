import { BookOpen, CheckCircle2, Clock3 } from "lucide-react";
import type { BackendTicket } from "@/lib/api/services/tickets";

type Props = { ticket: BackendTicket };

function readable(value: unknown) {
  return String(value || "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function TicketActivityEvidence({ ticket }: Props) {
  const sources = ticket.resolution_insights?.knowledge_sources || [];
  const uniqueExcerpts = Array.from(
    new Map(
      sources
        .filter((source) => source.excerpt?.trim())
        .map((source) => [source.excerpt!.trim(), source]),
    ).values(),
  ).slice(0, 4);
  const resolution = ticket.resolution || {};
  const milestones = [
    {
      title: "Ticket received",
      detail: `Received through ${readable(ticket.source)}`,
      date: ticket.created_at,
    },
    {
      title: "Current ticket state",
      detail: `${readable(ticket.status)} · ${readable(ticket.category)} · ${readable(ticket.priority)} priority`,
      date: null,
    },
    ...(resolution.draft_response
      ? [
          {
            title: "Suggested response",
            detail: `Review status: ${readable(resolution.review_status || "Pending review")}`,
            date: null,
          },
        ]
      : []),
    ...(ticket.delivery?.delivered_at
      ? [
          {
            title: "Customer response delivered",
            detail: "The support response was marked as delivered.",
            date: ticket.delivery.delivered_at,
          },
        ]
      : []),
  ];

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(300px,0.85fr)]">
      <section className="rounded-xl border bg-card p-4 sm:p-5">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-primary" />
          <h2 className="text-base font-semibold">Relevant support guidance</h2>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">
          Relevant excerpts from your connected support knowledge, presented in
          context.
        </p>
        {uniqueExcerpts.length ? (
          <div className="mt-4 space-y-3">
            {uniqueExcerpts.map((source, index) => (
              <details
                key={`${source.excerpt}-${index}`}
                className="group rounded-lg border p-3"
                open={index === 0}
              >
                <summary className="cursor-pointer list-none">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-sm font-medium">
                      {index === 0
                        ? "Most relevant guidance"
                        : `Additional guidance ${index + 1}`}
                    </span>
                    <span className="text-xs text-muted-foreground group-open:hidden">
                      Expand
                    </span>
                    <span className="hidden text-xs text-muted-foreground group-open:inline">
                      Collapse
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted-foreground">
                    {source.excerpt}
                  </p>
                </summary>
                <div className="mt-3 border-t pt-3">
                  <p className="whitespace-pre-line text-sm leading-6 text-foreground/85">
                    {source.excerpt}
                  </p>
                </div>
              </details>
            ))}
          </div>
        ) : (
          <div className="mt-4 rounded-lg border border-dashed p-6 text-center">
            <p className="text-sm font-medium">
              No supporting excerpts available
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Relevant guidance will appear here when the resolution workflow
              retrieves it.
            </p>
          </div>
        )}
      </section>

      <section className="rounded-xl border bg-card p-4 sm:p-5">
        <div className="flex items-center gap-2">
          <Clock3 className="h-4 w-4 text-primary" />
          <h2 className="text-base font-semibold">Ticket activity</h2>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">
          Key support-workflow milestones recorded for this ticket.
        </p>
        <ol className="mt-5 space-y-5">
          {milestones.map((milestone, index) => (
            <li key={milestone.title} className="flex gap-3">
              <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-muted">
                <CheckCircle2 className="h-4 w-4 text-muted-foreground" />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-medium">{milestone.title}</p>
                <p className="mt-0.5 text-xs leading-5 text-muted-foreground">
                  {milestone.detail}
                </p>
                {milestone.date && (
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {new Date(milestone.date).toLocaleString()}
                  </p>
                )}
              </div>
            </li>
          ))}
        </ol>
        <div className="mt-5 border-t pt-4">
          <p className="text-xs text-muted-foreground">Last updated</p>
          <p className="mt-1 text-sm font-medium">
            {new Date(ticket.updated_at).toLocaleString()}
          </p>
        </div>
      </section>
    </div>
  );
}
