"use client";

import { useEffect, useMemo, useState } from "react";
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

function parseEmailDraft(content: string): { subject: string; body: string } {
  const normalized = content
    .replace(/^```(?:text|markdown)?\s*/i, "")
    .replace(/\s*```$/, "")
    .trim();

  const subjectMatch = normalized.match(/^\s*Subject\s*:\s*(.*)$/im);
  const bodyMatch = normalized.match(/^\s*Body\s*:\s*([\s\S]*)$/im);

  if (subjectMatch || bodyMatch) {
    const subject = subjectMatch?.[1]?.trim() || "";
    let body = bodyMatch?.[1]?.trim() || "";

    if (!body && subjectMatch) {
      const subjectLineEnd =
        normalized.indexOf(subjectMatch[0]) + subjectMatch[0].length;
      body = normalized.slice(subjectLineEnd).replace(/^\s+/, "").trim();
    }

    return { subject, body };
  }

  // Fallback for a model response that returns a subject line followed by the body
  // without explicit section labels.
  const lines = normalized.split(/\r?\n/);
  if (lines.length > 1 && lines[0].trim().length <= 180) {
    return {
      subject: lines[0].replace(/^Subject\s*:\s*/i, "").trim(),
      body: lines.slice(1).join("\n").trim(),
    };
  }

  return { subject: "", body: normalized };
}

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
  "h-10 w-full rounded-lg border border-input bg-background/70 px-3 text-sm text-foreground shadow-sm placeholder:text-muted-foreground/80 outline-none transition-colors focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/20";
const textareaClass =
  "min-h-28 w-full rounded-lg border border-input bg-background/70 p-3 text-sm text-foreground shadow-sm placeholder:text-muted-foreground/80 outline-none transition-colors focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/20";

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
  const providerAccent =
    provider === "gmail"
      ? "bg-violet-500/10 text-violet-700 dark:text-violet-300"
      : provider === "slack"
        ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
        : provider === "hubspot"
          ? "bg-orange-500/10 text-orange-700 dark:text-orange-300"
          : "bg-muted text-muted-foreground";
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
  const selectedDraftRecord = drafts.find(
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
          const raw = metadata.drafts as
            | {
                drafts?: Array<Record<string, unknown>>;
                data?: Array<Record<string, unknown>>;
              }
            | Array<Record<string, unknown>>;
          const items = Array.isArray(raw)
            ? raw
            : raw?.drafts || raw?.data || [];
          setDrafts(items);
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
    const target =
      action === "GMAIL_SEND_EMAIL"
        ? "email subject and body"
        : action === "SLACK_CHAT_POST_MESSAGE"
          ? "Slack message"
          : action === "HUBSPOT_CREATE_TICKET"
            ? "ticket subject and description"
            : "internal note";
    setDrafting(true);
    try {
      const instruction = [
        `Draft ${target} for the currently open support ticket.`,
        "Use only facts from the ticket context. Do not invent facts.",
        action === "HUBSPOT_CREATE_NOTE"
          ? "Write a concise, professional CRM internal note for the support team. Include only relevant ticket facts: the customer's issue, impact, troubleshooting already attempted, current ticket status, and actionable next steps. Do not include a subject, title, or Body: label. Exclude AI prompts, previous generated drafts, provider/tool execution details, integration or API errors, debugging logs, source lists, unrelated ticket history, and speculative claims. Do not repeat sensitive customer information unless essential to resolving the issue. Prefer a short, scannable note with clear paragraphs or bullets."
          : action === "GMAIL_SEND_EMAIL"
            ? "Return exactly two sections: Subject: ... and Body: ..."
            : action === "HUBSPOT_CREATE_TICKET"
              ? "Return exactly two sections: Subject: ... and Description: ..."
              : "Return only the draft content as plain text.",
        aiInstructions.trim()
          ? `Additional instructions: ${aiInstructions.trim()}`
          : "",
      ]
        .filter(Boolean)
        .join("\n");
      const started = await ticketsApi.chat(
        ticketId,
        instruction,
        conversationId,
      );
      let status = await ticketsApi.chatExecution(
        ticketId,
        started.execution_id,
      );
      for (
        let attempt = 0;
        attempt < 120 && ["queued", "running"].includes(status.status);
        attempt++
      ) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        status = await ticketsApi.chatExecution(ticketId, started.execution_id);
      }
      if (status.status !== "completed")
        throw new Error(status.error || "AI drafting did not complete.");
      const conversation = await ticketsApi.conversation(
        ticketId,
        started.conversation_id,
      );
      const generated = [...conversation.messages]
        .reverse()
        .find((message) => message.role === "assistant")
        ?.content?.trim();
      if (!generated) throw new Error("The AI did not return draft content.");
      if (action === "GMAIL_SEND_EMAIL") {
        const emailDraft = parseEmailDraft(generated);
        if (!emailDraft.subject && !emailDraft.body) {
          throw new Error("The AI returned an empty email draft.");
        }
        if (emailDraft.subject) setSubject(emailDraft.subject);
        setBody(emailDraft.body);
      } else if (action === "SLACK_CHAT_POST_MESSAGE") setBody(generated);
      else if (action === "HUBSPOT_CREATE_TICKET") {
        const lines = generated.split(/\\r?\\n/);
        const titleLine = lines.find((line) => /^Subject:/i.test(line));
        if (titleLine)
          setSubject(titleLine.replace(/^Subject:\\s*/i, "").trim());
        setBody(
          generated
            .replace(/^Subject:.*\\r?\\n?/im, "")
            .replace(/^Description:\\s*/im, "")
            .trim(),
        );
      } else setNote(generated);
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

  return (
    <section
      className="my-3 rounded-xl border border-border bg-card p-3 text-card-foreground shadow-sm sm:p-4"
      data-provider={provider}
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <span className={`h-2 w-2 rounded-full ${providerAccent}`} />
          {title}
        </div>
        <span className="rounded-full bg-muted px-2 py-1 text-[10px] font-medium text-muted-foreground">
          Ticket-scoped form
        </span>
      </div>
      <div className="grid gap-3">
        {[
          "GMAIL_SEND_EMAIL",
          "SLACK_CHAT_POST_MESSAGE",
          "HUBSPOT_CREATE_TICKET",
          "HUBSPOT_CREATE_NOTE",
        ].includes(action) && (
          <input
            className={inputClass}
            value={aiInstructions}
            onChange={(e) => setAiInstructions(e.target.value)}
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
                onChange={(e) => setTo(e.target.value)}
                placeholder="name@example.com"
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Cc
                <input
                  className={inputClass}
                  value={cc}
                  onChange={(e) => setCc(e.target.value)}
                  placeholder="Optional"
                />
              </label>
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Bcc
                <input
                  className={inputClass}
                  value={bcc}
                  onChange={(e) => setBcc(e.target.value)}
                  placeholder="Optional"
                />
              </label>
            </div>
            <input
              className={inputClass}
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Subject"
            />
            <Textarea
              className={textareaClass}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write the email..."
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={() => void draftWithAI()}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={() => void execute()}
                disabled={busy}
                className="rounded-lg"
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
                options={drafts.flatMap((draft, index) => {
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
                    (header) => String(header.name).toLowerCase() === "subject",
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
                })}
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
              onClick={() => void execute()}
              disabled={busy || !selectedDraft}
              className="justify-self-end rounded-lg"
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
                  onClick={() => setCount(v)}
                  className={`rounded-lg border px-3 py-2 text-sm font-medium transition-colors ${count === v ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground hover:bg-accent"}`}
                >
                  {v}
                </button>
              ))}
            </div>
            <input
              className={inputClass}
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Optional: subject contains..."
            />
            <Button
              type="button"
              onClick={() => void execute()}
              disabled={busy}
              className="justify-self-end"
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
                  onClick={() => setCount(value)}
                  disabled={busy}
                  aria-pressed={count === value}
                  className={`rounded-lg border px-3 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${count === value ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground hover:bg-accent"}`}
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
              onClick={() => void execute()}
              disabled={busy}
              className="justify-self-end"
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
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write your message..."
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={() => void draftWithAI()}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={() => void execute()}
                disabled={busy}
                className="rounded-lg"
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
              onChange={(e) => {
                setChannel(e.target.value);
                window.localStorage.setItem(
                  `ticket-chat-slack-channel:${connectionId}`,
                  e.target.value,
                );
              }}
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
              onClick={() => void execute()}
              disabled={busy}
              className="justify-self-end"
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
                  onClick={() => setSearchBy(v)}
                  className={`rounded-md px-3 py-2 text-xs ${searchBy === v ? "bg-primary text-primary-foreground" : "bg-muted"}`}
                >
                  {label}
                </button>
              ))}
            </div>
            <input
              className={inputClass}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                searchBy === "contact_email" || searchBy === "email"
                  ? "contact@example.com"
                  : "Search..."
              }
            />
            <Button
              type="button"
              onClick={() => void execute()}
              disabled={busy}
              className="justify-self-end"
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
              onChange={(e) => setSubject(e.target.value)}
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
              onChange={(e) => setBody(e.target.value)}
              placeholder="Description"
            />
            <div className="flex items-center justify-between">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                onClick={() => void draftWithAI()}
                disabled={drafting}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                {drafting ? "Drafting…" : "Draft with AI"}
              </Button>
              <Button
                type="button"
                onClick={() => void execute()}
                disabled={busy}
                className="rounded-lg"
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
              onChange={(e) => setTargetTicket(e.target.value)}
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
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Internal note content"
                />
                <div className="flex items-center justify-between gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-9 rounded-lg px-3 text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
                    onClick={() => void draftWithAI()}
                    disabled={drafting}
                  >
                    <Sparkles className="mr-2 h-4 w-4" />
                    {drafting ? "Drafting…" : "Draft with AI"}
                  </Button>
                  <Button
                    type="button"
                    onClick={() => void execute()}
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
                onClick={() => void execute()}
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
