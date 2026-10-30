"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertOctagon,
  ArrowLeft,
  CheckCheck,
  Info,
  PenLine,
  ShieldCheck,
  ThumbsDown,
  TriangleAlert,
} from "lucide-react";
import { toast } from "sonner";

import { tickets } from "@/lib/mock-data";
import {
  Panel,
  Pill,
  PriorityBadge,
  PrototypeNote,
  StatusBadge,
} from "@/components/primitives";
import { SourceList } from "@/components/SourceCitations";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

export default function TicketDetailPage() {
  const params = useParams<{ ticketId: string }>();
  const ticket = tickets.find((item) => item.id === params.ticketId);

  if (!ticket) {
    return (
      <div className="mx-auto flex min-h-[60vh] max-w-lg flex-col items-center justify-center text-center">
        <div className="grid h-12 w-12 place-items-center rounded-xl border bg-muted/30 text-muted-foreground">
          <AlertOctagon className="h-5 w-5" />
        </div>
        <h1 className="mt-4 text-lg font-semibold">Ticket not found</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          This ticket may have been removed or the ID is incorrect.
        </p>
        <Button asChild variant="outline" className="mt-5">
          <Link href="/inbox">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to inbox
          </Link>
        </Button>
      </div>
    );
  }

  return <TicketReview ticket={ticket} />;
}

type Ticket = (typeof tickets)[number];

function TicketReview({ ticket }: { ticket: Ticket }) {
  const [draft, setDraft] = useState(ticket.draft);
  const [editing, setEditing] = useState(false);
  const [review, setReview] = useState<string>(ticket.reviewStatus);
  const [status, setStatus] = useState(ticket.status);

  const edited = draft !== ticket.draft;

  const fallbackDraft =
    "Hi there,\n\nThanks for reaching out. We're looking into this and will follow up shortly with next steps.\n\nBest,\nMaya";

  function decide(
    label: string,
    nextStatus: typeof status,
    message: string,
  ) {
    setReview(label);
    setStatus(nextStatus);
    setEditing(false);

    toast.success(message, {
      description:
        "Demo only — this decision is held in the page and is not saved to a backend.",
    });
  }

  return (
    <div className="mx-auto w-full max-w-[1600px] space-y-6">
      <div className="space-y-4">
        <Link
          href="/inbox"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to inbox
        </Link>

        <div className="flex flex-col gap-4 border-b pb-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-xs font-medium text-muted-foreground">
              {ticket.id} <span className="mx-1.5">·</span>
              {ticket.source} <span className="mx-1.5">·</span>
              Received {ticket.received}
            </p>

            <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
              {ticket.subject}
            </h1>

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <StatusBadge status={status} />
              <PriorityBadge priority={ticket.priority} />
              <Pill>{ticket.category}</Pill>
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                decide("Escalated", "Escalated", "Ticket escalated")
              }
            >
              <AlertOctagon className="mr-2 h-4 w-4" />
              Escalate
            </Button>

            <Button
              size="sm"
              onClick={() =>
                decide(review, "Resolved", "Marked as resolved")
              }
              disabled={status === "Resolved"}
            >
              <CheckCheck className="mr-2 h-4 w-4" />
              Mark resolved
            </Button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="min-w-0 space-y-5 xl:col-span-2">
          <Panel
            title="Customer message"
            description="Original message received from the customer."
          >
            <div className="flex gap-3">
              <div className="grid h-10 w-10 shrink-0 place-items-center rounded-full border bg-muted/40 text-sm font-semibold text-foreground">
                {ticket.customer
                  .split(" ")
                  .map((part) => part[0])
                  .join("")}
              </div>

              <div className="min-w-0 flex-1">
                <p className="break-words text-sm font-semibold">
                  {ticket.customer}
                </p>
                <p className="mt-0.5 break-all text-xs text-muted-foreground">
                  {ticket.email}
                </p>
                <div className="mt-4 whitespace-pre-line text-sm leading-7 text-foreground/90">
                  {ticket.message}
                </div>
              </div>
            </div>
          </Panel>

          <Panel
            title="Suggested response"
            description="AI-generated draft based on the retrieved knowledge. Review it before taking any customer-facing action."
            action={
              <div className="flex flex-wrap gap-1.5">
                <Pill
                  tone={
                    ticket.draftStatus === "Generated"
                      ? "ai"
                      : ticket.draftStatus === "Fallback"
                        ? "warning"
                        : "neutral"
                  }
                >
                  Draft: {ticket.draftStatus}
                </Pill>

                <Pill
                  tone={
                    review === "Approved for manual send"
                      ? "success"
                      : review === "Rejected"
                        ? "danger"
                        : review === "Escalated"
                          ? "ai"
                          : "warning"
                  }
                >
                  {review}
                  {edited ? " · edited" : ""}
                </Pill>
              </div>
            }
          >
            {ticket.draftStatus === "Not generated" && !editing ? (
              <div className="rounded-xl border border-dashed bg-muted/10 px-5 py-8 text-center">
                <div className="mx-auto grid h-10 w-10 place-items-center rounded-xl border bg-background text-muted-foreground">
                  <Info className="h-4 w-4" />
                </div>
                <p className="mt-3 text-sm font-medium">
                  No suggested response available
                </p>
                <p className="mx-auto mt-1 max-w-sm text-xs leading-relaxed text-muted-foreground">
                  No supporting evidence was available to generate a response.
                  You can write a reply manually.
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-4"
                  onClick={() => setEditing(true)}
                >
                  <PenLine className="mr-2 h-4 w-4" />
                  Write reply manually
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {ticket.draftStatus === "Fallback" && (
                  <div className="flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2.5 text-xs leading-relaxed text-amber-700 dark:text-amber-400">
                    <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
                    A safe fallback reply is shown because no relevant evidence
                    was retrieved. Review it carefully before approval.
                  </div>
                )}

                <Textarea
                  aria-label="Suggested reply"
                  value={
                    draft ||
                    (ticket.draftStatus === "Fallback" ? fallbackDraft : "")
                  }
                  readOnly={!editing}
                  onChange={(event) => setDraft(event.target.value)}
                  className={`min-h-64 resize-y text-sm leading-7 ${
                    editing
                      ? "bg-background"
                      : "border-transparent bg-muted/30 focus-visible:ring-0"
                  }`}
                />
              </div>
            )}

            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                onClick={() =>
                  decide(
                    "Approved for manual send",
                    status === "Resolved" ? "Resolved" : "Awaiting review",
                    "Approved for manual send",
                  )
                }
              >
                <ShieldCheck className="mr-2 h-4 w-4" />
                Approve for manual send
              </Button>

              <Button
                variant="outline"
                onClick={() => setEditing((current) => !current)}
              >
                <PenLine className="mr-2 h-4 w-4" />
                {editing ? "Done editing" : "Edit reply"}
              </Button>

              <Button
                variant="outline"
                onClick={() =>
                  decide("Rejected", "Rejected", "Draft rejected")
                }
              >
                <ThumbsDown className="mr-2 h-4 w-4" />
                Reject
              </Button>
            </div>

            <div className="mt-4 flex items-start gap-2 border-t pt-3 text-xs leading-relaxed text-muted-foreground">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              Approval records your decision only. It does not send an email.
              Sending the response remains a separate, manual step.
            </div>
          </Panel>

          <Panel
            title="Retrieved knowledge"
            description="Knowledge-base passages supplied as evidence for this ticket."
          >
            <SourceList sources={ticket.passages} />
          </Panel>
        </div>

        <aside className="space-y-5">
          <Panel
            title="Triage summary"
            description="AI assessment of the incoming request."
          >
            <dl className="grid grid-cols-2 gap-x-3 gap-y-4 text-sm">
              <div>
                <dt className="text-xs text-muted-foreground">Category</dt>
                <dd className="mt-1 font-medium">{ticket.category}</dd>
              </div>

              <div>
                <dt className="text-xs text-muted-foreground">Priority</dt>
                <dd className="mt-1">
                  <PriorityBadge priority={ticket.priority} />
                </dd>
              </div>

              {ticket.triage.confidence !== undefined && (
                <div className="col-span-2">
                  <dt className="flex justify-between text-xs text-muted-foreground">
                    <span>Triage confidence</span>
                    <span className="font-medium text-foreground">
                      {Math.round(ticket.triage.confidence * 100)}%
                    </span>
                  </dt>
                  <dd className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted">
                    <span
                      className="block h-full rounded-full bg-primary transition-all"
                      style={{
                        width: `${ticket.triage.confidence * 100}%`,
                      }}
                    />
                  </dd>
                </div>
              )}
            </dl>

            <div className="mt-5 border-t pt-4">
              <p className="text-xs font-medium text-muted-foreground">
                Detected signals
              </p>
              <ul className="mt-2 flex flex-wrap gap-1.5">
                {ticket.triage.signals.map((signal) => (
                  <li key={signal}>
                    <Pill tone="info">{signal}</Pill>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-5">
              <p className="text-xs font-medium text-muted-foreground">
                Recommended action
              </p>
              <p className="mt-2 rounded-lg border bg-muted/20 p-3 text-sm leading-relaxed">
                {ticket.triage.recommendedAction}
              </p>
            </div>
          </Panel>

          <Panel title="Ticket details">
            <dl className="space-y-3 text-sm">
              {[
                ["Customer", ticket.customer],
                ["Company", ticket.company],
                ["Email", ticket.email],
                ["Source", ticket.source],
                ["Received", ticket.received],
                ["Ticket ID", ticket.id],
              ].map(([label, value]) => (
                <div
                  key={label}
                  className="flex items-start justify-between gap-4"
                >
                  <dt className="shrink-0 text-muted-foreground">{label}</dt>
                  <dd className="min-w-0 break-all text-right font-medium">
                    {value}
                  </dd>
                </div>
              ))}
            </dl>
          </Panel>

          <Panel
            title="Customer history"
            description="Previous support interactions."
          >
            {ticket.history.length > 0 ? (
              <ul className="space-y-3">
                {ticket.history.map((item) => (
                  <li
                    key={item.subject}
                    className="flex items-start justify-between gap-3 text-sm"
                  >
                    <span className="min-w-0 leading-relaxed">
                      {item.subject}
                    </span>
                    <span className="shrink-0 text-xs text-muted-foreground">
                      {item.date}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">
                No previous tickets from this customer.
              </p>
            )}
          </Panel>

          <PrototypeNote>
            Actions on this page update local state only and are not persisted.
          </PrototypeNote>
        </aside>
      </div>
    </div>
  );
}