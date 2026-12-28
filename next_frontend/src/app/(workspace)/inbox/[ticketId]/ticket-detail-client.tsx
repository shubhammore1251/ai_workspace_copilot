"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
} from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertOctagon,
  ArrowLeft,
  CheckCheck,
  Info,
  PenLine,
  ThumbsDown,
  RefreshCw,
  Send,
  Loader2,
  MessageSquare,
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
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { TicketActivityEvidence } from "@/components/tickets/ticket-activity-evidence";
import { TicketIntelligenceChat } from "@/components/tickets/ticket-intelligence-chat";
import { ConfirmDelete, EditTitle } from "@/components/tickets/ticket-dialogs";
import { ticketsApi, type BackendTicket } from "@/lib/api/services/tickets";
import type { Priority, TicketStatus } from "@/lib/mock-data";
import { useTicketStore } from "@/store/ticket-store";
import { cn } from "cn";

function label(value: unknown) {
  if (typeof value !== "string" || !value) return "—";
  return value.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const MIN_WIDTH = 650;
const MAX_WIDTH = 1400;

export default function TicketDetailClient() {
  const params = useParams<{ ticketId: string }>();
  const ticketId = params.ticketId;
  const [ticket, setTicket] = useState<BackendTicket | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [draftInstructions, setDraftInstructions] = useState("");
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [activeGenerationRunId, setActiveGenerationRunId] = useState<
    string | null
  >(null);
  const generationLockRef = useRef(false);
  const editingRef = useRef(false);
  const [activeAction, setActiveAction] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const refreshTicketCounts = useTicketStore(
    (state) => state.refreshTicketCounts,
  );

  const [sheetWidth, setSheetWidth] = useState<number | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const draggingRef = useRef(false);

  const isAtMinWidth = sheetWidth !== null && sheetWidth <= MIN_WIDTH + 4;

  const loadTicket = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await ticketsApi.detail(ticketId);
      setTicket(result);
      if (!editingRef.current) {
        setDraft(String(result.resolution?.draft_response || ""));
      }
      const status = String(
        result.resolution?.execution_status || "",
      ).toLowerCase();
      if (["queued", "running"].includes(status)) {
        const runId = String(result.resolution?.active_workflow_run_id || "");
        generationLockRef.current = true;
        setActiveGenerationRunId(runId || null);
        setIsGenerating(true);
      }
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
    editingRef.current = editing;
  }, [editing]);

  // Poll the exact run returned by POST /resolve. Never poll the ticket's
  // previous execution status: it may still describe the last completed run.
  useEffect(() => {
    if (!isGenerating || !activeGenerationRunId) return;

    let cancelled = false;
    let requestInFlight = false;

    const pollGeneration = async () => {
      if (cancelled || requestInFlight) return;
      requestInFlight = true;

      try {
        const workflow = await ticketsApi.workflowStatus(
          ticketId,
          activeGenerationRunId,
        );
        if (cancelled) return;

        const workflowStatus = String(workflow.status || "").toLowerCase();
        if (
          !["awaiting_review", "completed", "failed", "succeeded"].includes(
            workflowStatus,
          )
        ) {
          return;
        }

        // The run itself is terminal. Fetch the latest ticket once, then
        // replace only the suggested response and release the button lock.
        const latest = await ticketsApi.detail(ticketId);
        if (cancelled) return;

        const latestDraft = String(latest.resolution?.draft_response || "");
        const failed =
          workflowStatus === "failed" ||
          String(latest.resolution?.execution_status || "").toLowerCase() ===
            "failed";

        const isCurrentRun =
          String(latest.resolution?.active_workflow_run_id || "") ===
          activeGenerationRunId;
        const draftApplied =
          !failed &&
          isCurrentRun &&
          latestDraft.trim().length > 0 &&
          !editingRef.current;

        if (draftApplied) {
          setDraft(latestDraft);
          setTicket(latest);
        }

        generationLockRef.current = false;
        setActiveGenerationRunId(null);
        setIsGenerating(false);

        if (failed) {
          const message = String(
            latest.resolution?.execution_error ||
              workflow.error_message ||
              "Draft generation failed.",
          );
          setActionError(message);
          toast.error(message);
        } else if (draftApplied) {
          setActionError(null);
          toast.success("Latest response has been updated.");
        } else if (editingRef.current) {
          setActionError(
            "Generation finished. Your current edits were preserved; reload the generated draft when ready.",
          );
          toast.info("Generation finished. Your unsaved edits were preserved.");
        } else {
          setActionError(
            "Generation finished, but the current workflow did not provide a new draft.",
          );
          toast.error(
            "The generated draft could not be applied. Refresh the ticket before retrying.",
          );
        }
      } catch {
        // Keep polling this run after transient network errors.
      } finally {
        requestInFlight = false;
      }
    };

    void pollGeneration();
    const timer = window.setInterval(() => void pollGeneration(), 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [isGenerating, activeGenerationRunId, ticketId]);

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
      if (decision === "reject") {
        const runId = String(
          updated.resolution?.active_workflow_run_id || "",
        ).trim();
        if (!runId) {
          throw new Error(
            "The rejection was recorded, but no replacement workflow run was returned.",
          );
        }
        generationLockRef.current = true;
        setActiveGenerationRunId(runId);
        setIsGenerating(true);
        setDraft(String(updated.resolution?.draft_response || draft));
      } else {
        setDraft(String(updated.resolution?.draft_response || draft));
      }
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

  const generateDraft = async (instructions?: string) => {
    const emailSendStatus = String(ticket?.resolution?.email_send_status || "");

    if (
      !ticket ||
      saving ||
      generationLockRef.current ||
      isGenerating ||
      ticket.status === "resolved" ||
      ticket.status === "escalated" ||
      emailSendStatus === "sent"
    ) {
      return;
    }

    const previousRunId = String(
      ticket.resolution?.active_workflow_run_id || "",
    ).trim();

    generationLockRef.current = true;
    setActiveGenerationRunId(null);
    setIsGenerating(true);
    setSaving(true);
    setActionError(null);
    toast.info("Response generation started. Preparing your draft…");

    const findNewRunId = async () => {
      // A timed-out HTTP response does not mean the server rejected the
      // request. The API persists the new run ID before enqueueing Celery.
      // Reconcile quietly without touching visible ticket/page state.
      for (let attempt = 0; attempt < 12; attempt += 1) {
        try {
          const persisted = await ticketsApi.detail(ticket.id, 10_000);
          const candidate = String(
            persisted.resolution?.active_workflow_run_id || "",
          ).trim();

          if (candidate && candidate !== previousRunId) {
            return candidate;
          }
        } catch {
          // A transient read timeout is expected to be recoverable.
        }

        if (attempt < 11) {
          await new Promise((resolve) => window.setTimeout(resolve, 5_000));
        }
      }

      return "";
    };

    try {
      const normalizedInstructions = instructions?.trim() || undefined;
      let runId = "";

      try {
        const accepted = await ticketsApi.resolve(
          ticket.id,
          undefined,
          normalizedInstructions,
        );
        runId = String(
          accepted.resolution?.active_workflow_run_id || "",
        ).trim();
      } catch (requestError) {
        const message =
          requestError instanceof Error ? requestError.message : "";
        const isAmbiguousRequestFailure =
          /timeout|network|temporar|already in progress/i.test(message);

        if (!isAmbiguousRequestFailure) {
          throw requestError;
        }
      }

      if (!runId || runId === previousRunId) {
        runId = await findNewRunId();
      }

      if (!runId) {
        throw new Error(
          "Could not confirm the new generation run. Check the ticket API logs before retrying.",
        );
      }

      setDraftInstructions("");
      setActiveGenerationRunId(runId);
      // Poll only this run. The page and ticket details remain untouched until
      // the final draft is fetched and applied to the suggested-response field.
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "Could not start response generation.";

      generationLockRef.current = false;
      setActiveGenerationRunId(null);
      setIsGenerating(false);
      setActionError(message);
      toast.error(message);
    } finally {
      setSaving(false);
    }
  };

  const triage = ticket?.triage || {};
  const resolution = ticket?.resolution || {};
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
  const delivery = ticket?.delivery;

  const handleRetryLoad = () => void loadTicket();

  const handleOpenAssistant = () => setAssistantOpen(true);

  const handleEscalate = () => void perform("escalate", "Ticket escalated");

  const handleResolve = () =>
    void perform("resolve", "Ticket marked as resolved");

  const handleGenerateDraft = () => void generateDraft();
  // A reply typed by the operator uses no AI.
  const [writing, setWriting] = useState(false);
  const handleSaveReply = async () => {
    await perform("edit", "Reply saved. Approve it to send.");
    setWriting(false);
  };
  const handleRegenerateDraft = () => void generateDraft(draftInstructions);

  const handleRetrySend = () => void retrySend();

  const handleApproveDraft = () => void perform("approve", "Approved and sent");

  const handleRejectDraft = () =>
    void perform("reject", "Draft rejected; replacement draft queued");

  const handleEditDraft = () => {
    if (editing) void perform("edit", "Draft changes saved");
    else setEditing(true);
  };

  const handleDraftChange = (event: ChangeEvent<HTMLTextAreaElement>) => {
    setDraft(event.target.value);
  };

  const [titleDraft, setTitleDraft] = useState<string | null>(null);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  const handleEditTitle = () => setTitleDraft(ticket?.subject ?? "");

  const handleSaveTitle = async () => {
    if (!ticket || !titleDraft?.trim()) return;
    try {
      const updated = await ticketsApi.updateSubject(
        ticket.id,
        titleDraft.trim(),
      );
      setTicket(updated);
      setTitleDraft(null);
      toast.success("Ticket title updated.");
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Could not update title.",
      );
    }
  };

  const handleDeleteTicket = () => setConfirmingDelete(true);

  const handleConfirmDelete = async () => {
    if (!ticket) return;
    try {
      await ticketsApi.deleteTicket(ticket.id);
      window.location.href = "/inbox";
    } catch (err) {
      setConfirmingDelete(false);
      toast.error(
        err instanceof Error ? err.message : "Could not delete ticket.",
      );
    }
  };

  const handleExportTicket = () => {
    if (!ticket) return;
    const escapeHtml = (value: string) =>
      value.replace(
        /[&<>]/g,
        (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[character]!,
      );
    const html = `<!doctype html><html><head><title>${escapeHtml(ticket.subject)}</title><style>body{font:14px Arial;padding:32px;color:#111}h1{font-size:22px}dt{font-weight:bold;margin-top:14px}dd{margin:4px 0;white-space:pre-wrap}</style></head><body><h1>${escapeHtml(ticket.subject)}</h1><dl><dt>Ticket ID</dt><dd>${escapeHtml(ticket.id)}</dd><dt>Status</dt><dd>${escapeHtml(ticket.status)}</dd><dt>Priority</dt><dd>${escapeHtml(ticket.priority)}</dd><dt>Category</dt><dd>${escapeHtml(ticket.category || "—")}</dd><dt>Customer</dt><dd>${escapeHtml(ticket.customer_email || "—")}</dd><dt>Received</dt><dd>${escapeHtml(new Date(ticket.created_at).toLocaleString())}</dd><dt>Customer message</dt><dd>${escapeHtml(ticket.body)}</dd></dl></body></html>`;
    const printWindow = window.open("", "_blank");
    if (!printWindow) return;
    printWindow.document.write(html);
    printWindow.document.close();
    printWindow.focus();
    printWindow.print();
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    draggingRef.current = true;
    setIsDragging(true);
    e.currentTarget.setPointerCapture(e.pointerId);
    document.body.style.cursor = "ew-resize";
    document.body.style.userSelect = "none";
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current) return;
    const maxAllowed = Math.min(MAX_WIDTH, window.innerWidth * 0.98);
    const minAllowed = Math.min(MIN_WIDTH, maxAllowed);
    const nextWidth = Math.min(
      Math.max(window.innerWidth - e.clientX, minAllowed),
      maxAllowed,
    );
    setSheetWidth(nextWidth);
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current) return;
    draggingRef.current = false;
    setIsDragging(false);
    e.currentTarget.releasePointerCapture(e.pointerId);
    document.body.style.cursor = "";
    document.body.style.userSelect = "";
  };

  const handleOpenTicketAssistant = () => setActiveTab("assistant");
  const handleResetSheetWidth = () => setSheetWidth(null);

  const handleDialogInteractOutside: NonNullable<
    React.ComponentProps<typeof SheetContent>["onInteractOutside"]
  > = (event) => {
    event.preventDefault();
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
          <Button variant="outline" onClick={handleRetryLoad}>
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
              <Button size="sm" variant="ghost" onClick={handleEditTitle}>
                Edit title
              </Button>
              <Button
                size="sm"
                variant="ghost"
                className="text-destructive"
                onClick={handleDeleteTicket}
              >
                Delete ticket
              </Button>
              <Button size="sm" variant="outline" onClick={handleExportTicket}>
                Export ticket PDF
              </Button>
              <EditTitle
                value={titleDraft}
                onChange={setTitleDraft}
                onSave={handleSaveTitle}
              />
              <ConfirmDelete
                open={confirmingDelete}
                onCancel={() => setConfirmingDelete(false)}
                onConfirm={handleConfirmDelete}
              />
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
                                : ticket.status === "spam"
                                  ? "Spam"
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
              {ticket.status === "spam" && (
                <Pill>Held from AI: generate a response if it is genuine</Pill>
              )}
            </div>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={handleOpenAssistant}
              aria-label="Open Ticket Assistant"
            >
              <MessageSquare className="mr-2 h-4 w-4" />
              Ticket Assistant
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={saving || ticket.status === "escalated"}
              onClick={handleEscalate}
            >
              <AlertOctagon className="mr-2 h-4 w-4" />
              Escalate
            </Button>
            <Button
              size="sm"
              disabled={saving || ticket.status === "resolved"}
              onClick={handleResolve}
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
        <TabsList className="grid h-auto w-full grid-cols-2 sm:w-[360px]">
          <TabsTrigger value="overview">Overview</TabsTrigger>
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
                title="Conversation"
                description="The customer's message and the replies that followed."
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
                {ticket.messages?.map((message) => (
                  <div
                    key={`${message.at}-${message.from}`}
                    className={`mt-4 rounded-xl border p-4 ${message.from === "agent" ? "ml-8 bg-primary/5" : "mr-8 bg-muted/40"}`}
                  >
                    <p className="text-xs font-semibold text-muted-foreground">
                      {message.from === "agent" ? "You" : "Customer"} ·{" "}
                      {new Date(message.at).toLocaleString()}
                    </p>
                    <p className="mt-2 whitespace-pre-line break-words text-sm leading-6">
                      {message.text}
                    </p>
                  </div>
                ))}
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
                          {delivery?.label}: {delivery?.status_label}
                        </Pill>
                      )}
                  </div>
                }
              >
                {!draftAvailable && writing ? (
                  <div className="space-y-3">
                    <Textarea
                      autoFocus
                      aria-label="Your reply"
                      value={draft}
                      maxLength={2900}
                      onChange={handleDraftChange}
                      className="min-h-48 resize-y text-sm leading-7"
                    />
                    <div className="flex justify-end gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setWriting(false)}
                      >
                        Cancel
                      </Button>
                      <Button
                        size="sm"
                        disabled={saving || !draft.trim()}
                        onClick={handleSaveReply}
                      >
                        Save reply
                      </Button>
                    </div>
                  </div>
                ) : draftAvailable ? (
                  <Textarea
                    aria-label="Suggested reply"
                    value={draft}
                    readOnly={!editing}
                    onChange={handleDraftChange}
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
                      onClick={handleGenerateDraft}
                      disabled={saving || isGenerating}
                    >
                      {saving || isGenerating ? (
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      ) : (
                        <RefreshCw className="mr-2 h-4 w-4" />
                      )}
                      {saving || isGenerating
                        ? "Generating…"
                        : "Generate response"}
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="ml-2 mt-4"
                      disabled={saving || isGenerating}
                      onClick={() => setWriting(true)}
                    >
                      Write reply
                    </Button>
                  </div>
                )}
                {draftAvailable && (
                  <div className="mt-4 space-y-3">
                    <div className="rounded-xl border bg-muted/10 p-3">
                      <p className="text-sm font-medium">
                        Improve this response
                      </p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        Ask the AI to add detail, clarify steps, adjust tone, or
                        address something missing. It will re-check the ticket
                        and workspace knowledge before drafting again.
                      </p>
                      <Textarea
                        aria-label="Additional instructions for response regeneration"
                        value={draftInstructions}
                        onChange={(event) =>
                          setDraftInstructions(
                            event.target.value.slice(0, 2000),
                          )
                        }
                        placeholder="Optional instructions, e.g. Explain the troubleshooting steps in more detail and include the relevant policy timeline."
                        maxLength={2000}
                        rows={3}
                        disabled={saving || editing}
                        className="mt-3 resize-y bg-background text-sm"
                      />
                      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs text-muted-foreground">
                          {draftInstructions.length}/2000 characters
                        </span>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={handleRegenerateDraft}
                          disabled={
                            saving ||
                            isGenerating ||
                            editing ||
                            resolution.email_send_status === "sent"
                          }
                        >
                          {saving || isGenerating ? (
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          ) : (
                            <RefreshCw className="mr-2 h-4 w-4" />
                          )}
                          {isGenerating
                            ? "Generating…"
                            : draftInstructions.trim()
                              ? "Regenerate with instructions"
                              : "Regenerate response"}
                        </Button>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        onClick={handleApproveDraft}
                        disabled={
                          saving ||
                          editing ||
                          ticket.status === "approved_for_manual_send" ||
                          resolution.email_send_status === "sent" ||
                          !delivery?.available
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
                              : delivery?.channel === "webhook_callback"
                                ? "Approve & Send via Callback"
                                : delivery?.channel === "gmail_thread"
                                  ? "Approve & Reply"
                                  : ticket.source.toLowerCase() === "hubspot"
                                    ? "Customer Reply Unavailable"
                                    : "Delivery Not Configured"}
                      </Button>
                      <Button
                        variant="outline"
                        onClick={handleEditDraft}
                        disabled={saving}
                      >
                        <PenLine className="mr-2 h-4 w-4" />
                        {editing ? "Save changes" : "Edit reply"}
                      </Button>
                      <Button
                        variant="outline"
                        onClick={handleRejectDraft}
                        disabled={saving}
                      >
                        <ThumbsDown className="mr-2 h-4 w-4" />
                        Reject
                      </Button>
                      {delivery?.available &&
                        resolution.email_send_status === "failed" &&
                        resolution.email_send_retryable === true && (
                          <Button
                            variant="outline"
                            onClick={handleRetrySend}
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
                        )}{" "}
                    </div>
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
                  {delivery?.description}{" "}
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
                      {delivery?.label}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-muted-foreground">
                      Delivery status
                    </span>
                    <span className="text-right font-medium">
                      {delivery?.status_label}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {delivery?.description}
                  </p>
                  {delivery?.mode && (
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-muted-foreground">
                        Execution mode
                      </span>
                      <span className="text-right font-medium">
                        {label(delivery?.mode)}
                      </span>
                    </div>
                  )}
                  {delivery?.attempted_at && (
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-muted-foreground">
                        Last attempt
                      </span>
                      <span className="text-right font-medium">
                        {new Date(delivery?.attempted_at).toLocaleString()}
                      </span>
                    </div>
                  )}
                  {delivery?.delivered_at && (
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-muted-foreground">Delivered</span>
                      <span className="text-right font-medium">
                        {new Date(delivery?.delivered_at).toLocaleString()}
                      </span>
                    </div>
                  )}
                  {!delivery?.available &&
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
                        onClick={handleOpenTicketAssistant}
                      >
                        <PenLine className="mr-2 h-4 w-4" />
                        Open Ticket Assistant to add a note
                      </Button>
                    </div>
                  ) : !delivery?.available ? (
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
        <TabsContent value="activity" className="mt-0">
          <TicketActivityEvidence ticket={ticket} />
        </TabsContent>
      </Tabs>
      <Sheet open={assistantOpen} onOpenChange={setAssistantOpen}>
        {/* <SheetContent
          side="right"
          className="!flex !h-full !w-[min(1400px,98vw)] !max-w-none flex-col gap-0 overflow-hidden p-0"
          onInteractOutside={handleDialogInteractOutside}
        >
          <SheetHeader className="shrink-0 border-b px-5 py-4 pr-12 text-left">
            <SheetTitle className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-primary" />
              Ticket Assistant
            </SheetTitle>
            <SheetDescription className="line-clamp-1">
              #{ticket.id} · {ticket.subject} · {label(ticket.status)} ·{" "}
              {label(ticket.priority)} priority
            </SheetDescription>
          </SheetHeader>
          <div className="min-h-0 flex-1 overflow-hidden p-3 sm:p-5">
            <TicketIntelligenceChat ticketId={ticket.id} contactEmail={ticket.customer_email} />
          </div>
        </SheetContent> */}
        <SheetContent
          side="right"
          overlayClassName={cn(
            "transition-all duration-200",
            isAtMinWidth
              ? "!backdrop-blur-none !bg-black/10"
              : "backdrop-blur-sm bg-black/40",
          )}
          style={
            sheetWidth !== null
              ? { width: `${sheetWidth}px`, minWidth: `${MIN_WIDTH}px` }
              : undefined
          }
          className={cn(
            "!flex !h-full !max-w-[98vw] flex-col gap-0 overflow-hidden p-0",
            sheetWidth === null && "!w-[min(1400px,98vw)]",
            isDragging && "!transition-none",
          )}
          onInteractOutside={handleDialogInteractOutside}
        >
          {/* Left-edge drag handle */}
          <div
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize Ticket Assistant"
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            onDoubleClick={handleResetSheetWidth}
            className="group absolute inset-y-0 left-0 z-50 flex w-3 touch-none cursor-ew-resize items-center justify-center hover:bg-primary/15 active:bg-primary/25"
          >
            <div className="h-10 w-1 rounded-full bg-muted-foreground/30 transition-colors group-hover:bg-primary" />
          </div>

          <SheetHeader className="shrink-0 border-b px-5 py-4 pr-12 text-left">
            <SheetTitle className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-primary" />
              Ticket Assistant
            </SheetTitle>
            <SheetDescription className="line-clamp-1">
              #{ticket.id} · {ticket.subject} · {label(ticket.status)} ·{" "}
              {label(ticket.priority)} priority
            </SheetDescription>
          </SheetHeader>

          {/* Inner wrapper prevents child elements from squishing below MIN_WIDTH */}
          <div className="min-h-0 flex-1 overflow-x-auto overflow-y-hidden p-3 sm:p-5">
            <div className="h-full min-w-[420px]">
              <TicketIntelligenceChat
                ticketId={ticket.id}
                contactEmail={ticket.customer_email}
              />
            </div>
          </div>
        </SheetContent>
      </Sheet>
    </div>
  );
}
