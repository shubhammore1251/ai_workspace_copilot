"use client";

import { useEffect, useMemo, useState, type ChangeEvent } from "react";
import { toast } from "sonner";
import { Sparkles, Loader2, Search, Send, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ticketsApi } from "@/lib/api/services/tickets";

type Props = {
  ticketId: string;
  connectionId: string;
  actionName: string;
  contactEmail?: string | null;
  conversationId?: string | null;
  onCompleted?: (
    result: unknown,
    conversationId: string,
    executionId: string,
  ) => void | Promise<void>;
};

type Channel = {
  id?: string;
  name?: string;
  num_members?: number;
  member_count?: number;
  purpose?: string;
  topic?: string | { value?: string };
};

/**
 * Composio metadata can wrap Gmail drafts in several response envelopes.
 * Normalize to an array at the boundary so render code never calls array
 * methods on an API response object.
 */
function normalizeDraftList(
  value: unknown,
  depth = 0,
): Array<Record<string, unknown>> {
  if (depth > 6 || value == null) return [];
  if (Array.isArray(value)) {
    return value.filter(
      (item): item is Record<string, unknown> =>
        !!item && typeof item === "object" && !Array.isArray(item),
    );
  }
  if (typeof value !== "object") return [];

  const record = value as Record<string, unknown>;
  for (const key of [
    "drafts",
    "items",
    "results",
    "data",
    "response",
    "result",
    "output",
  ]) {
    if (record[key] != null) {
      const normalized = normalizeDraftList(record[key], depth + 1);
      if (normalized.length > 0 || Array.isArray(record[key]))
        return normalized;
    }
  }

  // A single draft object is also a valid provider response.
  if (record.id || record.draft_id || record.message) return [record];
  return [];
}

function normalizeSlackChannels(value: unknown): Channel[] {
  if (Array.isArray(value)) {
    return value.filter(
      (item): item is Channel =>
        Boolean(item) && typeof item === "object" && !Array.isArray(item),
    );
  }

  if (!value || typeof value !== "object") return [];

  const record = value as Record<string, unknown>;
  for (const key of ["channels", "data", "items", "results"]) {
    const nested = record[key];
    if (nested !== undefined && nested !== value) {
      const normalized = normalizeSlackChannels(nested);
      if (normalized.length > 0 || Array.isArray(nested)) return normalized;
    }
  }

  return [];
}

type HubSpotPipeline = {
  value: string;
  label: string;
  stages: Array<{ value: string; label: string }>;
};

type ActionSelectOption = { value: string; label: string };

function ActionSelect({
  value,
  onValueChange,
  placeholder,
  options,
  disabled = false,
  className,
}: {
  value: string;
  onValueChange: (value: string) => void;
  placeholder: string;
  options: ActionSelectOption[];
  disabled?: boolean;
  className?: string;
}) {
  return (
    <Select value={value} onValueChange={onValueChange} disabled={disabled}>
      <SelectTrigger
        className={`h-10 w-full rounded-lg border-input bg-background text-foreground shadow-sm ${className || ""}`}
      >
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent
        position="popper"
        sideOffset={4}
        className="z-[120] max-h-60 border-border bg-popover text-popover-foreground shadow-xl"
      >
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function readStoredSlackChannels(connectionId: string): Channel[] {
  if (typeof window === "undefined") return [];

  try {
    const stored = window.localStorage.getItem(
      `ticket-chat-slack-channels:${connectionId}`,
    );
    return stored ? normalizeSlackChannels(JSON.parse(stored)) : [];
  } catch {
    return [];
  }
}

const inputClass =
  "h-11 w-full min-w-0 rounded-xl border border-border/80 bg-background px-3.5 text-sm text-foreground shadow-none placeholder:text-muted-foreground/70 outline-none transition-all focus-visible:border-primary/60 focus-visible:ring-2 focus-visible:ring-primary/20";
const textareaClass =
  "min-h-28 w-full min-w-0 resize-y rounded-xl border border-border/80 bg-background p-3.5 text-sm leading-6 text-foreground shadow-none placeholder:text-muted-foreground/70 outline-none transition-all focus-visible:border-primary/60 focus-visible:ring-2 focus-visible:ring-primary/20";

export function TicketChatActionForm({
  ticketId,
  connectionId,
  actionName,
  contactEmail,
  conversationId,
  onCompleted,
}: Props) {
  const action = actionName.toUpperCase();
  const provider = action.split("_")[0].toLowerCase();
  const providerAccent = "bg-primary";
  const [busy, setBusy] = useState(false);
  const [to, setTo] = useState(contactEmail || "");
  const [cc, setCc] = useState("");
  const [bcc, setBcc] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [count, setCount] = useState("5");
  const [filter, setFilter] = useState("");
  const [channel, setChannel] = useState(() =>
    typeof window === "undefined"
      ? ""
      : window.localStorage.getItem(
          `ticket-chat-slack-channel:${connectionId}`,
        ) || "",
  );
  const [channels, setChannels] = useState<Channel[]>(() =>
    readStoredSlackChannels(connectionId),
  );
  const [query, setQuery] = useState(contactEmail || "");
  const [searchBy, setSearchBy] = useState("contact_email");
  const [priority, setPriority] = useState("");
  const [pipeline, setPipeline] = useState("");
  const [status, setStatus] = useState("");
  const [metadataLoading, setMetadataLoading] = useState(false);
  const [metadataError, setMetadataError] = useState("");
  const [targetTicket, setTargetTicket] = useState("");
  const [note, setNote] = useState("");
  const [drafts, setDrafts] = useState<Array<Record<string, unknown>>>([]);
  const [selectedDraft, setSelectedDraft] = useState("");
  const selectedDraftRecord = (Array.isArray(drafts) ? drafts : []).find(
    (draft) => String(draft.id || draft.draft_id || "") === selectedDraft,
  );
  const [hubspotFields, setHubspotFields] = useState<
    Record<
      string,
      { label: string; options: { label: string; value: string }[] }
    >
  >({});

  const [hubspotPipelines, setHubspotPipelines] = useState<HubSpotPipeline[]>(
    [],
  );

  useEffect(() => {
    setMetadataError("");
  }, [action, connectionId]);

  useEffect(() => {
    if (
      ![
        "GMAIL_SEND_DRAFT",
        "SLACK_CHAT_POST_MESSAGE",
        "HUBSPOT_CREATE_TICKET",
        "HUBSPOT_UPDATE_TICKET",
      ].includes(action)
    )
      return;
    let cancelled = false;
    setMetadataLoading(true);
    setMetadataError("");
    ticketsApi
      .actionMetadata(ticketId, connectionId)
      .then((metadata) => {
        if (cancelled) return;
        if (action === "SLACK_CHAT_POST_MESSAGE") {
          const items = normalizeSlackChannels(metadata.channels);
          setChannels(items);
          window.localStorage.setItem(
            `ticket-chat-slack-channels:${connectionId}`,
            JSON.stringify(items),
          );
        } else if (action === "GMAIL_SEND_DRAFT") {
          setDrafts(normalizeDraftList(metadata.drafts));
        } else {
          const fields = metadata.fields || {};
          const pipelines = metadata.pipelines || [];
          setHubspotFields(fields);
          setHubspotPipelines(pipelines);
          if (
            !fields.hs_ticket_priority?.options?.length ||
            !pipelines.some((item) => item.stages.length > 0)
          ) {
            setMetadataError(
              "HubSpot did not return ticket priority or pipeline-stage options. Check the connected account's CRM ticket permissions and metadata action configuration.",
            );
          } else if (pipelines.length > 0) {
            setPipeline((current) => current || pipelines[0].value);
          }
        }
      })
      .catch((error) => {
        if (!cancelled) {
          const message =
            error instanceof Error
              ? error.message
              : "Could not load live provider metadata.";
          setMetadataError(message);
          toast.error(message);
        }
      })
      .finally(() => {
        if (!cancelled) setMetadataLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [action, connectionId, ticketId]);

  const title = useMemo(
    () =>
      ({
        GMAIL_SEND_EMAIL: "Gmail · Send email",
        GMAIL_FETCH_EMAILS: "Gmail · Fetch emails",
        GMAIL_SEND_DRAFT: "Gmail · Send draft",
        SLACK_LIST_CONVERSATIONS: "Slack · List channels",
        SLACK_CHAT_POST_MESSAGE: "Slack · Post message",
        SLACK_FETCH_CONVERSATION_HISTORY: "Slack · Read channel messages",
        HUBSPOT_CREATE_TICKET: "HubSpot · Create ticket",
        HUBSPOT_SEARCH_TICKETS: "HubSpot · Search tickets",
        HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA: "HubSpot · Search contacts",
        HUBSPOT_UPDATE_TICKET: "HubSpot · Update ticket",
        HUBSPOT_CREATE_NOTE: "HubSpot · Add internal ticket note",
      })[action] || action.replaceAll("_", " "),
    [action],
  );

  const execute = async () => {
    if (busy) return;
    let args: Record<string, unknown> = {};
    if (action === "GMAIL_SEND_EMAIL") {
      const recipients = to
        .split(/[;,\s]+/)
        .map((v) => v.trim())
        .filter(Boolean);
      if (!recipients.length || !subject.trim() || !body.trim()) {
        toast.error("Enter a recipient, subject, and email body.");
        return;
      }
      args = {
        to: recipients,
        cc: cc.split(/[;,\s]+/).filter(Boolean),
        bcc: bcc.split(/[;,\s]+/).filter(Boolean),
        subject,
        body,
      };
    } else if (action === "GMAIL_FETCH_EMAILS") {
      args = {
        max_results: Number(count),
        ...(filter.trim() ? { subject: filter.trim() } : {}),
      };
    } else if (action === "SLACK_LIST_CONVERSATIONS") {
      args = { limit: Number(count) };
    } else if (action === "SLACK_CHAT_POST_MESSAGE") {
      if (!channel || !body.trim()) {
        toast.error("Choose a channel and enter a message.");
        return;
      }
      args = { channel, text: body };
    } else if (action === "SLACK_FETCH_CONVERSATION_HISTORY") {
      if (!channel) {
        toast.error("Choose a channel.");
        return;
      }
      args = { channel, limit: Number(count) };
    } else if (
      action === "HUBSPOT_SEARCH_TICKETS" ||
      action === "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA"
    ) {
      if (!query.trim()) {
        toast.error("Enter a search value.");
        return;
      }
      args = { query: query.trim(), search_by: searchBy };
    } else if (action === "HUBSPOT_CREATE_TICKET") {
      if (!subject.trim() || !body.trim()) {
        toast.error("Enter a subject and description.");
        return;
      }
      if (!priority || !status) {
        toast.error("Select a HubSpot priority and ticket stage.");
        return;
      }
      args = {
        subject,
        content: body,
        hs_ticket_priority: priority,
        hs_pipeline_stage: status,
        ...(pipeline ? { hs_pipeline: pipeline } : {}),
      };
    } else if (action === "HUBSPOT_UPDATE_TICKET") {
      if (!targetTicket.trim() || !status) {
        toast.error("Select a ticket and status.");
        return;
      }
      args = {
        ticket_id: targetTicket.trim(),
        properties: {
          hs_pipeline_stage: status,
          ...(pipeline ? { hs_pipeline: pipeline } : {}),
        },
      };
    } else if (action === "HUBSPOT_CREATE_NOTE") {
      if (!note.trim() || !targetTicket.trim()) {
        toast.error("Enter the note and associated HubSpot ticket ID.");
        return;
      }
      args = {
        body: note,
        hubspot_ticket_id: targetTicket.trim(),
      };
    } else if (action === "GMAIL_SEND_DRAFT") {
      if (!selectedDraft) {
        toast.error("Select a Gmail draft.");
        return;
      }
      args = { draft_id: selectedDraft };
    }
    setBusy(true);
    try {
      const queued = await ticketsApi.executeChatAction(ticketId, {
        connection_id: connectionId,
        action_name: action,
        arguments: args,
        conversation_id: conversationId,
      });
      let execution = await ticketsApi.chatExecution(
        ticketId,
        queued.execution_id,
      );
      for (
        let attempt = 0;
        attempt < 180 && ["queued", "running"].includes(execution.status);
        attempt++
      ) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        execution = await ticketsApi.chatExecution(
          ticketId,
          queued.execution_id,
        );
      }
      if (execution.status !== "completed") {
        if (execution.status === "failed") {
          await onCompleted?.(
            execution.result,
            queued.conversation_id,
            queued.execution_id,
          );
        }
        throw new Error(
          execution.error ||
            (["queued", "running"].includes(execution.status)
              ? "The action is still running in the background. It will continue even if you leave this page."
              : "The background action failed."),
        );
      }
      const actionResult = execution.result;
      await onCompleted?.(
        actionResult,
        queued.conversation_id,
        queued.execution_id,
      );
      if (action === "SLACK_LIST_CONVERSATIONS") {
        const items = normalizeSlackChannels(actionResult);
        setChannels(items);
        window.localStorage.setItem(
          `ticket-chat-slack-channels:${connectionId}`,
          JSON.stringify(items),
        );
      }
      toast.success("Action completed.");
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "The action could not be completed.",
      );
    } finally {
      setBusy(false);
    }
  };

  const [aiInstructions, setAiInstructions] = useState("");
  const [drafting, setDrafting] = useState(false);
  const draftWithAI = async () => {
    if (drafting) return;
    const draftAction:
      | "gmail_send_email"
      | "slack_post_message"
      | "hubspot_create_ticket"
      | "hubspot_internal_note"
      | null =
      action === "GMAIL_SEND_EMAIL"
        ? "gmail_send_email"
        : action === "SLACK_CHAT_POST_MESSAGE"
          ? "slack_post_message"
          : action === "HUBSPOT_CREATE_TICKET"
            ? "hubspot_create_ticket"
            : action === "HUBSPOT_CREATE_NOTE"
              ? "hubspot_internal_note"
              : null;
    if (!draftAction) {
      toast.error("AI drafting is not available for this action.");
      return;
    }

    setDrafting(true);
    try {
      const started = await ticketsApi.chat(
        ticketId,
        `Draft with AI: ${draftAction.replaceAll("_", " ")}`,
        conversationId,
        [],
        null,
        null,
        null,
        null,
        {
          action: draftAction,
          additional_instructions: aiInstructions.trim(),
        },
      );
      let status = await ticketsApi.chatExecution(
        ticketId,
        started.execution_id,
      );
      for (
        let attempt = 0;
        attempt < 120 &&
        (["queued", "running"].includes(status.status) ||
          (status.status === "completed" &&
            (!status.draft_result || typeof status.draft_result !== "object")));
        attempt++
      ) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        status = await ticketsApi.chatExecution(ticketId, started.execution_id);
      }
      if (status.status !== "completed") {
        throw new Error(status.error || "AI drafting did not complete.");
      }
      // Drafts are deliberately not conversation messages. The backend returns
      // structured fields transiently through the Celery execution result.
      const generated = status.draft_result;
      if (!generated || typeof generated !== "object") {
        throw new Error(
          "Draft generation completed, but its form fields were not returned. Please retry.",
        );
      }

      if (action === "GMAIL_SEND_EMAIL") {
        const draftSubject = String(generated.subject || "").trim();
        const draftBody = String(generated.body || "").trim();
        if (!draftSubject && !draftBody) {
          throw new Error("The AI returned an empty email draft.");
        }
        if (draftSubject) setSubject(draftSubject);
        setBody(draftBody);
      } else if (action === "SLACK_CHAT_POST_MESSAGE") {
        const message = String(generated.message || "").trim();
        if (!message)
          throw new Error("The AI returned an empty Slack message.");
        setBody(message);
      } else if (action === "HUBSPOT_CREATE_TICKET") {
        const draftSubject = String(generated.subject || "").trim();
        const description = String(generated.description || "").trim();
        if (!draftSubject && !description) {
          throw new Error("The AI returned an empty HubSpot ticket draft.");
        }
        setSubject(draftSubject);
        setBody(description);
      } else {
        const note = String(generated.body || "").trim();
        if (!note) throw new Error("The AI returned an empty internal note.");
        setNote(note);
      }
      toast.success(
        "Draft added to the form. Review and edit it before submitting.",
      );
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : "AI drafting failed.",
      );
    } finally {
      setDrafting(false);
    }
  };

  const handleAiInstructionsChange = (event: ChangeEvent<HTMLInputElement>) => {
    setAiInstructions(event.target.value);
  };
  const handleToChange = (event: ChangeEvent<HTMLInputElement>) => setTo(event.target.value);
  const handleCcChange = (event: ChangeEvent<HTMLInputElement>) => setCc(event.target.value);
  const handleBccChange = (event: ChangeEvent<HTMLInputElement>) => setBcc(event.target.value);
  const handleSubjectChange = (event: ChangeEvent<HTMLInputElement>) => setSubject(event.target.value);
  const handleBodyChange = (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setBody(event.target.value);
  const handleFilterChange = (event: ChangeEvent<HTMLInputElement>) => setFilter(event.target.value);
  const handleChannelChange = (event: ChangeEvent<HTMLInputElement>) => {
    setChannel(event.target.value);
    window.localStorage.setItem(
      `ticket-chat-slack-channel:${connectionId}`,
      event.target.value,
    );
  };
  const handleQueryChange = (event: ChangeEvent<HTMLInputElement>) => setQuery(event.target.value);
  const handleTargetTicketChange = (event: ChangeEvent<HTMLInputElement>) => setTargetTicket(event.target.value);
  const handleNoteChange = (event: ChangeEvent<HTMLTextAreaElement>) => setNote(event.target.value);
  const handleCountSelection = (value: string) => () => setCount(value);
  const handleSearchBySelection = (value: string) => () => setSearchBy(value);

  return (
    <section
      className="my-2.5 rounded-2xl border border-border/80 bg-card p-3.5 text-card-foreground shadow-sm sm:p-4"
      data-provider={provider}
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <span className={`h-2 w-2 shrink-0 rounded-full ${providerAccent}`} />
          {title}
        </div>
        <span className="shrink-0 rounded-full border border-border/70 bg-muted/60 px-2.5 py-1 text-[10px] font-medium text-muted-foreground">
          {[
            "GMAIL_FETCH_EMAILS",
            "SLACK_LIST_CONVERSATIONS",
            "SLACK_FETCH_CONVERSATION_HISTORY",
            "HUBSPOT_SEARCH_TICKETS",
            "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA",
          ].includes(action)
            ? "No prompt needed"
            : "Ticket-scoped"}
        </span>
      </div>
      <div className="grid min-w-0 gap-3.5">
        {[
          "GMAIL_SEND_EMAIL",
          "SLACK_CHAT_POST_MESSAGE",
          "HUBSPOT_CREATE_TICKET",
          "HUBSPOT_CREATE_NOTE",
        ].includes(action) && (
          <input
            className={inputClass}
            value={aiInstructions}
            onChange={handleAiInstructionsChange}
            placeholder="Optional extra instructions for AI (tone, details...)"
          />
        )}
        {action === "GMAIL_SEND_EMAIL" && (
          <>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              To
              <input
                className={inputClass}
                value={to}
                onChange={handleToChange}
                placeholder="name@example.com"
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Cc
                <input
                  className={inputClass}
                  value={cc}
                  onChange={handleCcChange}
                  placeholder="Optional"
                />
              </label>
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Bcc
                <input
                  className={inputClass}
                  value={bcc}
                  onChange={handleBccChange}
                  placeholder="Optional"
                />
              </label>
            </div>
            <input
              className={inputClass}
              value={subject}
              onChange={handleSubjectChange}
              placeholder="Subject"
            />
            <Textarea
              className={textareaClass}
              value={body}
              onChange={handleBodyChange}
              placeholder="Write the email..."
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={draftWithAI}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
                className="h-10 rounded-xl px-5 font-semibold shadow-sm"
              >
                {busy ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Send className="mr-2 h-4 w-4" />
                )}
                Send
              </Button>
            </div>
          </>
        )}
        {action === "GMAIL_SEND_DRAFT" && (
          <>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              Draft
              <ActionSelect
                value={selectedDraft}
                onValueChange={setSelectedDraft}
                placeholder="Select a saved Gmail draft"
                options={(Array.isArray(drafts) ? drafts : []).flatMap(
                  (draft, index) => {
                    const id = String(draft.id || draft.draft_id || "");
                    if (!id) return [];
                    const message = (draft.message || draft) as Record<
                      string,
                      unknown
                    >;
                    const headers = ((
                      message.payload as Record<string, unknown> | undefined
                    )?.headers || []) as Array<Record<string, unknown>>;
                    const subjectHeader = headers.find(
                      (header) =>
                        String(header.name).toLowerCase() === "subject",
                    );
                    return [
                      {
                        value: id,
                        label: String(
                          draft.subject ||
                            subjectHeader?.value ||
                            `Draft ${index + 1}`,
                        ),
                      },
                    ];
                  },
                )}
                disabled={metadataLoading || drafts.length === 0}
              />
            </label>
            {selectedDraftRecord && (
              <div className="grid gap-2 rounded-lg border border-border bg-muted/40 p-3 text-sm">
                <div className="font-medium text-foreground">
                  {String(selectedDraftRecord.subject || "Draft preview")}
                </div>
                <div className="text-xs text-muted-foreground">
                  {String(
                    selectedDraftRecord.to ||
                      selectedDraftRecord.recipient ||
                      "Recipients are stored in the selected draft",
                  )}
                </div>
                <p className="max-h-28 overflow-auto whitespace-pre-wrap text-sm text-muted-foreground">
                  {String(
                    selectedDraftRecord.body ||
                      selectedDraftRecord.snippet ||
                      "Select this draft to send its saved content.",
                  )}
                </p>
              </div>
            )}
            <Button
              type="button"
              onClick={execute}
              disabled={busy || !selectedDraft}
              className="h-10 rounded-xl px-5 font-semibold shadow-sm"
            >
              {busy ? "Sending…" : "Send draft"}
            </Button>
          </>
        )}
        {action === "GMAIL_FETCH_EMAILS" && (
          <>
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-muted-foreground">
                Most recent
              </span>
              {["3", "5", "10"].map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={handleCountSelection(v)}
                  className={`rounded-xl border px-3.5 py-2 text-sm font-semibold transition-colors ${count === v ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground hover:bg-accent"}`}
                >
                  {v}
                </button>
              ))}
            </div>
            <input
              className={inputClass}
              value={filter}
              onChange={handleFilterChange}
              placeholder="Optional: subject contains..."
            />
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              {busy ? "Fetching…" : "Fetch"}
            </Button>
          </>
        )}
        {action === "SLACK_LIST_CONVERSATIONS" && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-muted-foreground">
                Channels to fetch
              </span>
              {["3", "5", "10"].map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={handleCountSelection(value)}
                  disabled={busy}
                  aria-pressed={count === value}
                  className={`rounded-xl border px-3.5 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${count === value ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground hover:bg-accent"}`}
                >
                  {value}
                </button>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              Fetch only the selected number of channels from your Slack
              workspace.
            </p>
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              <Play className="mr-2 h-4 w-4" />
              {busy ? "Fetching…" : "Fetch channels"}
            </Button>
          </>
        )}
        {action === "SLACK_CHAT_POST_MESSAGE" && (
          <>
            <label className="grid gap-1 text-xs text-muted-foreground">
              Channel
              <ActionSelect
                value={channel}
                onValueChange={(value) => {
                  setChannel(value);
                  window.localStorage.setItem(
                    `ticket-chat-slack-channel:${connectionId}`,
                    value,
                  );
                }}
                placeholder="Choose a Slack channel"
                options={channels.flatMap((item) => {
                  const value = item.id || item.name || "";
                  return value
                    ? [{ value, label: `#${item.name || value}` }]
                    : [];
                })}
                disabled={metadataLoading || channels.length === 0}
              />
              {channels.length === 0 && (
                <span className="text-xs text-muted-foreground">
                  {metadataLoading
                    ? "Loading channels…"
                    : "No channels were returned. Check Slack channel permissions."}
                </span>
              )}
            </label>
            <Textarea
              className={textareaClass}
              value={body}
              onChange={handleBodyChange}
              placeholder="Write your message..."
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={draftWithAI}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
                className="h-10 rounded-xl px-5 font-semibold shadow-sm"
              >
                Post
              </Button>
            </div>
          </>
        )}
        {action === "SLACK_FETCH_CONVERSATION_HISTORY" && (
          <>
            <input
              className={inputClass}
              value={channel}
              onChange={handleChannelChange}
              placeholder="Channel ID"
            />
            <ActionSelect
              value={count}
              onValueChange={setCount}
              placeholder="Message count"
              options={[
                { value: "3", label: "3 messages" },
                { value: "5", label: "5 messages" },
                { value: "10", label: "10 messages" },
              ]}
            />
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              Fetch messages
            </Button>
          </>
        )}
        {(action === "HUBSPOT_SEARCH_TICKETS" ||
          action === "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA") && (
          <>
            <div className="flex flex-wrap gap-2">
              {(action === "HUBSPOT_SEARCH_TICKETS"
                ? [
                    ["contact_email", "By contact email"],
                    ["ticket_id", "By ticket ID"],
                    ["keyword", "By keyword"],
                  ]
                : [
                    ["email", "By email"],
                    ["name", "By name"],
                    ["company", "By company"],
                  ]
              ).map(([v, label]) => (
                <button
                  key={v}
                  type="button"
                  onClick={handleSearchBySelection(v)}
                  className={`rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${searchBy === v ? "border-primary bg-primary text-primary-foreground shadow-sm" : "border-border/70 bg-muted/50 text-muted-foreground hover:bg-muted"}`}
                >
                  {label}
                </button>
              ))}
            </div>
            <input
              className={inputClass}
              value={query}
              onChange={handleQueryChange}
              placeholder={
                searchBy === "contact_email" || searchBy === "email"
                  ? "contact@example.com"
                  : "Search..."
              }
            />
            <Button
              type="button"
              onClick={execute}
              disabled={busy}
              className="h-10 justify-self-end rounded-xl px-5 font-semibold shadow-sm"
            >
              <Search className="mr-2 h-4 w-4" />
              Search
            </Button>
          </>
        )}
        {action === "HUBSPOT_CREATE_TICKET" && (
          <>
            <input
              className={inputClass}
              value={subject}
              onChange={handleSubjectChange}
              placeholder="Ticket subject"
            />
            {metadataLoading && (
              <p className="text-xs text-muted-foreground">
                Loading options from HubSpot…
              </p>
            )}
            {metadataError && (
              <p
                role="alert"
                className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-800 dark:text-amber-200"
              >
                {metadataError}
              </p>
            )}
            {hubspotPipelines?.length > 0 && (
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Pipeline
                <ActionSelect
                  value={pipeline}
                  onValueChange={(value) => {
                    setPipeline(value);
                    setStatus("");
                  }}
                  placeholder="Select pipeline"
                  options={hubspotPipelines.map((option) => ({
                    value: option.value,
                    label: option.label,
                  }))}
                  disabled={metadataLoading || hubspotPipelines.length === 0}
                />
              </label>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Priority
                <ActionSelect
                  value={priority}
                  onValueChange={setPriority}
                  placeholder="Select priority"
                  options={(
                    hubspotFields.hs_ticket_priority?.options || []
                  ).map((option) => ({
                    value: option.value,
                    label: option.label,
                  }))}
                  disabled={
                    metadataLoading ||
                    !(hubspotFields.hs_ticket_priority?.options || []).length
                  }
                />
              </label>
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Status
                <ActionSelect
                  value={status}
                  onValueChange={setStatus}
                  placeholder="Select status"
                  options={(
                    hubspotPipelines?.find((item) => item.value === pipeline)
                      ?.stages || []
                  ).map((option) => ({
                    value: option.value,
                    label: option.label,
                  }))}
                  disabled={
                    metadataLoading ||
                    !(
                      hubspotPipelines?.find((item) => item.value === pipeline)
                        ?.stages || []
                    ).length
                  }
                />
              </label>
            </div>

            <Textarea
              className={textareaClass}
              value={body}
              onChange={handleBodyChange}
              placeholder="Description"
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={draftWithAI}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
                className="h-10 rounded-xl px-5 font-semibold shadow-sm"
              >
                Create
              </Button>
            </div>
          </>
        )}
        {(action === "HUBSPOT_UPDATE_TICKET" ||
          action === "HUBSPOT_CREATE_NOTE") && (
          <>
            <input
              className={inputClass}
              value={targetTicket}
              onChange={handleTargetTicketChange}
              placeholder="HubSpot ticket ID"
            />
            {action === "HUBSPOT_UPDATE_TICKET" ? (
              <>
                <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                  Pipeline
                  <ActionSelect
                    value={pipeline}
                    onValueChange={(value) => {
                      setPipeline(value);
                      setStatus("");
                    }}
                    placeholder="Select pipeline"
                    options={hubspotPipelines.map((option) => ({
                      value: option.value,
                      label: option.label,
                    }))}
                    disabled={metadataLoading || hubspotPipelines.length === 0}
                  />
                </label>
                <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                  Status
                  <ActionSelect
                    value={status}
                    onValueChange={setStatus}
                    placeholder="Select status"
                    options={(
                      hubspotPipelines?.find((item) => item.value === pipeline)
                        ?.stages || []
                    ).map((option) => ({
                      value: option.value,
                      label: option.label,
                    }))}
                    disabled={
                      metadataLoading ||
                      !(
                        hubspotPipelines?.find(
                          (item) => item.value === pipeline,
                        )?.stages || []
                      ).length
                    }
                  />
                </label>
              </>
            ) : (
              <>
                <Textarea
                  className={textareaClass}
                  value={note}
                  onChange={handleNoteChange}
                  placeholder="Internal note content"
                />
                <div className="flex items-center justify-between gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                    onClick={draftWithAI}
                    disabled={drafting}
                  >
                    <Sparkles className="mr-2 h-4 w-4" />
                    {drafting ? "Drafting…" : "Draft with AI"}
                  </Button>
                  <Button
                    type="button"
                    onClick={execute}
                    disabled={busy}
                  >
                    Add note
                  </Button>
                </div>
              </>
            )}
            {action === "HUBSPOT_UPDATE_TICKET" && (
              <Button
                type="button"
                onClick={execute}
                disabled={busy}
              >
                Update
              </Button>
            )}
          </>
        )}
      </div>
    </section>
  );
}
