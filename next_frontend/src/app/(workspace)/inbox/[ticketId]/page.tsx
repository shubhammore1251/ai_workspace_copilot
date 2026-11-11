"use client";

import { useCallback, useEffect, useState } from "react";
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
  RefreshCw,
  Send,
  Loader2,
} from "lucide-react";
import { toast } from "sonner";
import {
  Panel,
  Pill,
  PriorityBadge,
  StatusBadge,
} from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { TicketActivityEvidence } from "@/components/tickets/ticket-activity-evidence";
import { TicketIntelligenceChat } from "@/components/tickets/ticket-intelligence-chat";
import { ticketsApi, type BackendTicket } from "@/lib/api/services/tickets";
import type { Priority, TicketStatus } from "@/lib/mock-data";
import { useTicketStore } from "@/store/ticket-store";

function label(value: string | null | undefined) {
  if (!value) return "—";
  return value.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function TicketDetailPage() {
  const params = useParams<{ ticketId: string }>();
  const ticketId = params.ticketId;
  const [ticket, setTicket] = useState<BackendTicket | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [draft, setDraft] = useState("");
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [activeAction, setActiveAction] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const refreshTicketCounts = useTicketStore(
    (state) => state.refreshTicketCounts,
  );

  const loadTicket = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await ticketsApi.detail(ticketId);
      setTicket(result);
      setDraft(String(result.resolution?.draft_response || ""));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load this ticket.",
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId]);

  useEffect(() => {
    void loadTicket();
  }, [loadTicket]);
  useEffect(() => {
    const executionStatus = String(ticket?.resolution?.execution_status || "");
    if (!["queued", "running"].includes(executionStatus)) return;
    const timer = window.setInterval(() => {
      void loadTicket();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [ticket?.resolution?.execution_status, loadTicket]);

  const perform = async (
    decision: "approve" | "edit" | "reject" | "escalate" | "resolve",
    successMessage: string,
  ) => {
    if (!ticket) return;
    setSaving(true);
    setActiveAction(decision);
    setActionError(null);
    try {
      const updated = await ticketsApi.review(
        ticket.id,
        decision,
        decision === "edit" ? draft : undefined,
      );
      setTicket(updated);
      await refreshTicketCounts(true);
      setDraft(String(updated.resolution?.draft_response || draft));
      setEditing(false);
      if (decision === "approve") {
        const sendStatus = String(updated.resolution?.email_send_status || "");
        if (sendStatus === "sent") {
          toast.success("Response approved and delivered to the customer.");
        } else {
          toast.error(
            String(
              updated.resolution?.email_send_error ||
                "Approval was recorded, but delivery was not confirmed.",
            ),
          );
        }
      } else {
        toast.success(successMessage);
      }
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "The ticket action failed.";
      setActionError(message);
      toast.error(message);
      // The approval decision may have been committed even when delivery
      // failed. Refresh to show the durable approval and email-send state.
      try {
        const refreshed = await ticketsApi.detail(ticket.id);
        setTicket(refreshed);
        await refreshTicketCounts(true);
        setDraft(String(refreshed.resolution?.draft_response || ""));
      } catch {
        // Keep the original delivery error visible if refresh also fails.
      }
    } finally {
      setSaving(false);
      setActiveAction(null);
    }
  };

  const retrySend = async () => {
    if (!ticket) return;
    setSaving(true);
    setActiveAction("send");
    setActionError(null);
    try {
      const updated = await ticketsApi.send(ticket.id);
      setTicket(updated);
      await refreshTicketCounts(true);
      toast.success("Response delivered to the customer.");
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "The response could not be sent.";
      setActionError(message);
      try {
        const refreshed = await ticketsApi.detail(ticket.id);
        setTicket(refreshed);
        await refreshTicketCounts(true);
      } catch {
        // Preserve the send error; a later refresh can reconcile ticket state.
      }
      toast.error(message);
    } finally {
      setSaving(false);
      setActiveAction(null);
    }
  };

  const generateDraft = async () => {
    if (!ticket) return;
    setSaving(true);
    try {
      const updated = await ticketsApi.resolve(ticket.id);
      setTicket(updated);
      await refreshTicketCounts(true);
      toast.success("Draft generation queued", {
        description:
          "The background worker will update this ticket when it finishes.",
      });
    } catch (err) {
      toast.error(
        err instanceof Error
          ? err.message
          : "Could not queue draft generation.",
      );
    } finally {
      setSaving(false);
    }
  };

  if (loading)
    return (
      <div className="p-8 text-sm text-muted-foreground">Loading ticket…</div>
    );
  if (error || !ticket)
    return (
      <div className="mx-auto flex min-h-[60vh] max-w-lg flex-col items-center justify-center text-center">
        <AlertOctagon className="h-8 w-8 text-muted-foreground" />
        <h1 className="mt-4 text-lg font-semibold">
          {error ? "Unable to load ticket" : "Ticket not found"}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {error || "This ticket may have been removed or the ID is incorrect."}
        </p>
        <div className="mt-5 flex gap-2">
          <Button variant="outline" onClick={() => void loadTicket()}>
            <RefreshCw className="mr-2 h-4 w-4" />
            Retry
          </Button>
          <Button asChild variant="outline">
            <Link href="/inbox">
              <ArrowLeft className="mr-2 h-4 w-4" />
              Back to inbox
            </Link>
          </Button>
        </div>
      </div>
    );

  const triage = ticket.triage || {};
  const resolution = ticket.resolution || {};
  const confidence =
    typeof triage.confidence === "number" ? triage.confidence : null;
  const signals = Array.isArray(triage.signals)
    ? triage.signals.filter((x): x is string => typeof x === "string")
    : [];
  const recommendedAction = String(
    triage.recommended_action ||
      triage.recommendedAction ||
      "No recommendation available.",
  );
  const reviewStatus = String(resolution.review_status || "pending_review");
  const executionStatus = String(resolution.execution_status || "");
  const draftAvailable = Boolean(draft.trim());
  const delivery = ticket.delivery;

  return (
    <div className="mx-auto w-full max-w-[1600px] space-y-6">
      <div className="space-y-4">
        <Link
          href="/inbox"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to inbox
        </Link>
        <div className="flex flex-col gap-4 border-b pb-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-xs font-medium text-muted-foreground">
              {ticket.id} · {label(ticket.source)} · Received{" "}
              {new Date(ticket.created_at).toLocaleString()}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                {ticket.subject}
              </h1>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  const subject = window.prompt(
                    "Edit ticket title",
                    ticket.subject,
                  );
                  if (subject?.trim())
                    void ticketsApi
                      .updateSubject(ticket.id, subject.trim())
                      .then(setTicket)
                      .then(() => toast.success("Ticket title updated."))
                      .catch((e) =>
                        toast.error(
                          e instanceof Error
                            ? e.message
                            : "Could not update title.",
                        ),
                      );
                }}
              >
                Edit title
              </Button>
              <Button
                size="sm"
                variant="ghost"
                className="text-destructive"
                onClick={() => {
                  if (
                    window.confirm(
                      "Delete this ticket and its conversation history permanently?",
                    )
                  )
                    void ticketsApi
                      .deleteTicket(ticket.id)
                      .then(() => {
                        window.location.href = "/inbox";
                      })
                      .catch((e) =>
                        toast.error(
                          e instanceof Error
                            ? e.message
                            : "Could not delete ticket.",
                        ),
                      );
                }}
              >
                Delete ticket
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  const escape = (value: string) =>
                    value.replace(
                      /[&<>]/g,
                      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]!,
                    );
                  const html = `<!doctype html><html><head><title>${escape(ticket.subject)}</title><style>body{font:14px Arial;padding:32px;color:#111}h1{font-size:22px}dt{font-weight:bold;margin-top:14px}dd{margin:4px 0;white-space:pre-wrap}</style></head><body><h1>${escape(ticket.subject)}</h1><dl><dt>Ticket ID</dt><dd>${escape(ticket.id)}</dd><dt>Status</dt><dd>${escape(ticket.status)}</dd><dt>Priority</dt><dd>${escape(ticket.priority)}</dd><dt>Category</dt><dd>${escape(ticket.category || "—")}</dd><dt>Customer</dt><dd>${escape(ticket.customer_email || "—")}</dd><dt>Received</dt><dd>${escape(new Date(ticket.created_at).toLocaleString())}</dd><dt>Customer message</dt><dd>${escape(ticket.body)}</dd></dl></body></html>`;
                  const w = window.open("", "_blank");
                  if (w) {
                    w.document.write(html);
                    w.document.close();
                    w.focus();
                    w.print();
                  }
                }}
              >
                Export ticket PDF
              </Button>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <StatusBadge
                status={
                  (ticket.status === "resolved"
                    ? "Resolved"
                    : ticket.status === "escalated"
                      ? "Escalated"
                      : ticket.status === "rejected"
                        ? "Rejected"
                        : ticket.status === "awaiting_review"
                          ? "Awaiting review"
                          : ticket.status === "approved_for_manual_send"
                            ? "Approved for manual send"
                            : ticket.status === "awaiting_customer"
                              ? "Awaiting customer"
                              : ticket.status === "possible_duplicate"
                                ? "Possible duplicate"
                                : "Open") as TicketStatus
                }
              />
              <PriorityBadge
                priority={
                  (ticket.priority === "normal"
                    ? "Medium"
                    : label(ticket.priority)) as Priority
                }
              />
              <Pill>{label(ticket.category)}</Pill>
            </div>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={saving || ticket.status === "escalated"}
              onClick={() => void perform("escalate", "Ticket escalated")}
            >
              <AlertOctagon className="mr-2 h-4 w-4" />
              Escalate
            </Button>
            <Button
              size="sm"
              disabled={saving || ticket.status === "resolved"}
              onClick={() =>
                void perform("resolve", "Ticket marked as resolved")
              }
            >
              <CheckCheck className="mr-2 h-4 w-4" />
              Mark resolved
            </Button>
          </div>
        </div>
      </div>

      <Tabs
        value={activeTab}
        onValueChange={setActiveTab}
        className="space-y-5"
      >
        <TabsList className="grid h-auto w-full grid-cols-3 sm:w-[520px]">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="assistant">Ticket Assistant</TabsTrigger>
          <TabsTrigger value="activity">Activity & Evidence</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="mt-0">
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
            <div className="min-w-0 space-y-5 xl:col-span-2">
              {ticket.resolution_insights?.issue.summary && (
                <Panel
                  title="AI assessment"
                  description="A concise support-focused summary of the complaint and recommended handling."
                >
                  <p className="text-sm leading-6">
                    {ticket.resolution_insights.issue.summary}
                  </p>
                  {ticket.resolution_insights.recommended_next_action && (
                    <div className="mt-3 rounded-lg bg-muted/40 p-3">
                      <p className="text-xs font-medium text-muted-foreground">
                        Recommended support action
                      </p>
                      <p className="mt-1 text-sm leading-5">
                        {ticket.resolution_insights.recommended_next_action}
                      </p>
                    </div>
                  )}
                </Panel>
              )}
              <Panel
                title="Customer message"
                description="Original message received from the customer."
              >
                <div className="flex gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-full border bg-muted/40 text-sm font-semibold">
                    {(ticket.customer_email || "C").slice(0, 2).toUpperCase()}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="break-all text-sm font-semibold">
                      {ticket.customer_email || "Customer email unavailable"}
                    </p>
                    <div className="mt-4 whitespace-pre-line text-sm leading-7 text-foreground/90">
                      {ticket.body}
                    </div>
                  </div>
                </div>
              </Panel>

              <Panel
                title="Suggested response"
                description="Review the generated draft before taking any customer-facing action."
                action={
                  <div className="flex flex-wrap gap-1.5">
                    <Pill tone={draftAvailable ? "ai" : "neutral"}>
                      Draft:{" "}
                      {draftAvailable
                        ? "Available"
                        : executionStatus || "Not generated"}
                    </Pill>
                    <Pill
                      tone={
                        reviewStatus.includes("approved")
                          ? "success"
                          : "warning"
                      }
                    >
                      {label(reviewStatus)}
                    </Pill>
                    {typeof resolution.email_send_status === "string" &&
                      resolution.email_send_status !== "not_sent" && (
                        <Pill
                          tone={
                            resolution.email_send_status === "sent"
                              ? "success"
                              : resolution.email_send_status === "failed" ||
                                  resolution.email_send_status === "unknown"
                                ? "danger"
                                : "warning"
                          }
                        >
                          {delivery.label}: {delivery.status_label}
                        </Pill>
                      )}
                  </div>
                }
              >
                {draftAvailable ? (
                  <Textarea
                    aria-label="Suggested reply"
                    value={draft}
                    readOnly={!editing}
                    onChange={(e) => setDraft(e.target.value)}
                    className={`min-h-64 resize-y text-sm leading-7 ${editing ? "bg-background" : "border-transparent bg-muted/30 focus-visible:ring-0"}`}
                  />
                ) : (
                  <div className="rounded-xl border border-dashed bg-muted/10 px-5 py-8 text-center">
                    <Info className="mx-auto h-5 w-5 text-muted-foreground" />
                    <p className="mt-3 text-sm font-medium">
                      No suggested response available yet
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Generate a draft using the support-resolution workflow.
                    </p>
                    {executionStatus === "failed" && (
                      <p className="mt-2 text-xs text-destructive">
                        {String(
                          resolution.execution_error ||
                            "Draft generation failed.",
                        )}
                      </p>
                    )}
                    <Button
                      size="sm"
                      className="mt-4"
                      onClick={() => void generateDraft()}
                      disabled={
                        saving ||
                        ["queued", "running"].includes(executionStatus)
                      }
                    >
                      <RefreshCw className="mr-2 h-4 w-4" />
                      {executionStatus === "queued" ||
                      executionStatus === "running"
                        ? "Generating…"
                        : "Generate response"}
                    </Button>
                  </div>
                )}
                {draftAvailable && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    <Button
                      onClick={() =>
                        void perform("approve", "Approved and sent")
                      }
                      disabled={
                        saving ||
                        editing ||
                        ticket.status === "approved_for_manual_send" ||
                        resolution.email_send_status === "sent" ||
                        !delivery.available
                      }
                    >
                      {activeAction === "approve" ? (
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      ) : (
                        <Send className="mr-2 h-4 w-4" />
                      )}
                      {activeAction === "approve"
                        ? "Sending..."
                        : resolution.email_send_status === "sent"
                          ? "Sent"
                          : ticket.status === "approved_for_manual_send"
                            ? "Approved"
                            : delivery.channel === "webhook_callback"
                              ? "Approve & Send via Callback"
                              : delivery.channel === "gmail_thread"
                                ? "Approve & Reply"
                                : ticket.source.toLowerCase() === "hubspot"
                                  ? "Customer Reply Unavailable"
                                  : "Delivery Not Configured"}
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() =>
                        editing
                          ? void perform("edit", "Draft changes saved")
                          : setEditing(true)
                      }
                      disabled={saving}
                    >
                      <PenLine className="mr-2 h-4 w-4" />
                      {editing ? "Save changes" : "Edit reply"}
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() =>
                        void perform(
                          "reject",
                          "Draft rejected; replacement draft queued",
                        )
                      }
                      disabled={saving}
                    >
                      <ThumbsDown className="mr-2 h-4 w-4" />
                      Reject
                    </Button>
                    {delivery.available &&
                      resolution.email_send_status === "failed" &&
                      resolution.email_send_retryable === true && (
                        <Button
                          variant="outline"
                          onClick={() => void retrySend()}
                          disabled={saving}
                        >
                          {activeAction === "send" ? (
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          ) : (
                            <RefreshCw className="mr-2 h-4 w-4" />
                          )}
                          {activeAction === "send"
                            ? "Sending..."
                            : "Retry sending"}
                        </Button>
                      )}
                  </div>
                )}
                {actionError && (
                  <p
                    role="alert"
                    className="mt-3 rounded-lg border border-destructive/30 bg-danger-soft p-3 text-xs text-danger"
                  >
                    {actionError}
                  </p>
                )}
                {typeof resolution.email_send_error === "string" &&
                  resolution.email_send_error && (
                    <p className="mt-3 rounded-lg border border-destructive/30 bg-danger-soft p-3 text-xs text-danger">
                      {resolution.email_send_error}
                    </p>
                  )}
                <div className="mt-4 flex items-start gap-2 border-t pt-3 text-xs leading-relaxed text-muted-foreground">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  {delivery.description}{" "}
                  {resolution.email_send_status === "unknown"
                    ? "Delivery could not be confirmed. Check the destination system before retrying."
                    : resolution.email_send_status === "failed"
                      ? "Review the delivery error before retrying."
                      : "Delivery status is recorded with this ticket."}
                </div>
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
                    <dd className="mt-1 font-medium">
                      {label(ticket.category)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Priority</dt>
                    <dd className="mt-1">
                      <PriorityBadge
                        priority={
                          (ticket.priority === "normal"
                            ? "Medium"
                            : label(ticket.priority)) as Priority
                        }
                      />
                    </dd>
                  </div>
                  {confidence !== null && (
                    <div className="col-span-2">
                      <dt className="flex justify-between text-xs text-muted-foreground">
                        <span>Triage confidence</span>
                        <span className="font-medium text-foreground">
                          {Math.round(confidence * 100)}%
                        </span>
                      </dt>
                      <dd className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted">
                        <span
                          className="block h-full rounded-full bg-primary"
                          style={{
                            width: `${Math.max(0, Math.min(100, confidence * 100))}%`,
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
                  {signals.length ? (
                    <ul className="mt-2 flex flex-wrap gap-1.5">
                      {signals.map((signal) => (
                        <li key={signal}>
                          <Pill tone="info">{label(signal)}</Pill>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-sm text-muted-foreground">
                      No signals recorded.
                    </p>
                  )}
                </div>
                <div className="mt-5">
                  <p className="text-xs font-medium text-muted-foreground">
                    Recommended action
                  </p>
                  <p className="mt-2 rounded-lg border bg-muted/20 p-3 text-sm leading-relaxed">
                    {label(recommendedAction)}
                  </p>
                </div>
                {Array.isArray(triage.missing_information) &&
                  triage.missing_information.length > 0 && (
                    <div className="mt-4">
                      <p className="text-xs font-medium text-muted-foreground">
                        Missing information
                      </p>
                      <p className="mt-2 text-sm">
                        {triage.missing_information
                          .map(String)
                          .map(label)
                          .join(", ")}
                      </p>
                    </div>
                  )}
              </Panel>
              <Panel title="Delivery details">
                <div className="space-y-3 text-sm">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-muted-foreground">Destination</span>
                    <span className="text-right font-medium">
                      {delivery.label}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-muted-foreground">
                      Delivery status
                    </span>
                    <span className="text-right font-medium">
                      {delivery.status_label}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {delivery.description}
                  </p>
                  {delivery.mode && (
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-muted-foreground">
                        Execution mode
                      </span>
                      <span className="text-right font-medium">
                        {label(delivery.mode)}
                      </span>
                    </div>
                  )}
                  {delivery.attempted_at && (
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-muted-foreground">
                        Last attempt
                      </span>
                      <span className="text-right font-medium">
                        {new Date(delivery.attempted_at).toLocaleString()}
                      </span>
                    </div>
                  )}
                  {delivery.delivered_at && (
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-muted-foreground">Delivered</span>
                      <span className="text-right font-medium">
                        {new Date(delivery.delivered_at).toLocaleString()}
                      </span>
                    </div>
                  )}
                  {!delivery.available &&
                  ticket.source.toLowerCase() === "hubspot" ? (
                    <div className="space-y-3 rounded-lg border border-sky-500/30 bg-sky-500/5 p-3">
                      <p className="text-xs leading-relaxed text-muted-foreground">
                        This HubSpot ticket has no customer conversation to
                        reply to. You can still add an internal note to its
                        HubSpot activity timeline.
                      </p>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="w-full"
                        onClick={() => setActiveTab("assistant")}
                      >
                        <PenLine className="mr-2 h-4 w-4" />
                        Open Ticket Assistant to add a note
                      </Button>
                    </div>
                  ) : !delivery.available ? (
                    <p className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-700 dark:text-amber-300">
                      Sending is disabled until a supported delivery destination
                      is configured.
                    </p>
                  ) : null}
                </div>
              </Panel>
              <Panel title="Ticket details">
                <dl className="space-y-3 text-sm">
                  {(
                    [
                      ["Customer", ticket.customer_email || "—"],
                      ["Source", label(ticket.source)],
                      [
                        "Received",
                        new Date(ticket.created_at).toLocaleString(),
                      ],
                      ["Updated", new Date(ticket.updated_at).toLocaleString()],
                      ["Ticket ID", ticket.id],
                      ["Duplicate of", ticket.duplicate_of || "—"],
                    ] as const
                  ).map(([name, value]) => (
                    <div
                      key={name}
                      className="flex items-start justify-between gap-4"
                    >
                      <dt className="shrink-0 text-muted-foreground">{name}</dt>
                      <dd className="min-w-0 break-all text-right font-medium">
                        {value}
                      </dd>
                    </div>
                  ))}
                </dl>
              </Panel>
              <Panel
                title="Customer history"
                description="Summary calculated during ticket triage."
              >
                {triage.customer_history &&
                typeof triage.customer_history === "object" ? (
                  <dl className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <dt className="text-muted-foreground">
                        Previous tickets
                      </dt>
                      <dd className="font-medium">
                        {String(
                          (triage.customer_history as Record<string, unknown>)
                            .tickets_seen ?? "—",
                        )}
                      </dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-muted-foreground">Open tickets</dt>
                      <dd className="font-medium">
                        {String(
                          (triage.customer_history as Record<string, unknown>)
                            .open_tickets ?? "—",
                        )}
                      </dd>
                    </div>
                  </dl>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    No customer-history summary is available.
                  </p>
                )}
              </Panel>
            </aside>
          </div>
        </TabsContent>
        <TabsContent value="assistant" className="mt-0">
          <TicketIntelligenceChat ticketId={ticket.id} />
        </TabsContent>
        <TabsContent value="activity" className="mt-0">
          <TicketActivityEvidence ticket={ticket} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
