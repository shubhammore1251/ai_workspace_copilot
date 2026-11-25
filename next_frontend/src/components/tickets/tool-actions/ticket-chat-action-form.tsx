"use client";

import { useEffect, useMemo, useState, type ChangeEvent } from "react";
import { toast } from "sonner";
import { ticketsApi } from "@/lib/api/services/tickets";
import {
  normalizeDraftList,
  normalizeSlackChannels,
  readStoredSlackChannels,
  type Channel,
  type HubSpotPipeline,
} from "@/components/tickets/tool-actions/ticket-chat-action-form-primitives";
import { TicketChatActionFields } from "@/components/tickets/tool-actions/ticket-chat-action-fields";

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
  onUsageLimitReached?: () => void;
};

export function TicketChatActionForm({
  ticketId,
  connectionId,
  actionName,
  contactEmail,
  conversationId,
  onCompleted,
  onUsageLimitReached,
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
      const details = (error as { details?: unknown } | null)?.details;
      if (
        details &&
        typeof details === "object" &&
        "code" in details &&
        (details as { code?: unknown }).code === "USAGE_LIMIT_REACHED" &&
        "metric" in details &&
        (details as { metric?: unknown }).metric ===
          "chat_messages_per_conversation"
      ) {
        onUsageLimitReached?.();
      }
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
  const handleToChange = (event: ChangeEvent<HTMLInputElement>) =>
    setTo(event.target.value);
  const handleCcChange = (event: ChangeEvent<HTMLInputElement>) =>
    setCc(event.target.value);
  const handleBccChange = (event: ChangeEvent<HTMLInputElement>) =>
    setBcc(event.target.value);
  const handleSubjectChange = (event: ChangeEvent<HTMLInputElement>) =>
    setSubject(event.target.value);
  const handleBodyChange = (
    event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
  ) => setBody(event.target.value);
  const handleFilterChange = (event: ChangeEvent<HTMLInputElement>) =>
    setFilter(event.target.value);
  const handleChannelChange = (event: ChangeEvent<HTMLInputElement>) => {
    setChannel(event.target.value);
    window.localStorage.setItem(
      `ticket-chat-slack-channel:${connectionId}`,
      event.target.value,
    );
  };
  const handleQueryChange = (event: ChangeEvent<HTMLInputElement>) =>
    setQuery(event.target.value);
  const handleTargetTicketChange = (event: ChangeEvent<HTMLInputElement>) =>
    setTargetTicket(event.target.value);
  const handleNoteChange = (event: ChangeEvent<HTMLTextAreaElement>) =>
    setNote(event.target.value);
  const handleCountSelection = (value: string) => () => setCount(value);
  const handleSearchBySelection = (value: string) => () => setSearchBy(value);
  const handleSlackChannelSelection = (value: string) => {
    setChannel(value);
    window.localStorage.setItem(
      `ticket-chat-slack-channel:${connectionId}`,
      value,
    );
  };
  const handlePipelineSelection = (value: string) => {
    setPipeline(value);
    setStatus("");
  };

  const isPromptlessAction = [
    "GMAIL_FETCH_EMAILS",
    "SLACK_LIST_CONVERSATIONS",
    "SLACK_FETCH_CONVERSATION_HISTORY",
    "HUBSPOT_SEARCH_TICKETS",
    "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA",
  ].includes(action);

  const draftOptions = useMemo(
    () =>
      drafts
        .map((draft) => {
          const value = String(draft.id || draft.draft_id || "");
          const subject = String(draft.subject || "Untitled draft");

          return value ? { value, label: subject } : null;
        })
        .filter(
          (option): option is { value: string; label: string } =>
            option !== null,
        ),
    [drafts],
  );

  const selectedPipelineStages =
    hubspotPipelines.find((item) => item.value === pipeline)?.stages ?? [];

  const priorityOptions = hubspotFields.hs_ticket_priority?.options ?? [];

  const searchByOptions: Array<[string, string]> = [
    ["contact_email", "Contact email"],
    ["email", "Email"],
  ];

  const actionFieldsState = {
    action,
    aiInstructions,
    to,
    cc,
    bcc,
    subject,
    body,
    count,
    filter,
    channel,
    channels,
    query,
    searchBy,
    priority,
    pipeline,
    status,
    metadataLoading,
    metadataError,
    targetTicket,
    note,
    drafts,
    selectedDraft,
    selectedDraftRecord,
    hubspotFields,
    hubspotPipelines,
    draftOptions,
    selectedPipelineStages,
    priorityOptions,
    searchByOptions,
    busy,
    drafting,
  };

  const actionFieldsHandlers = {
    onAiInstructionsChange: handleAiInstructionsChange,
    onToChange: handleToChange,
    onCcChange: handleCcChange,
    onBccChange: handleBccChange,
    onSubjectChange: handleSubjectChange,
    onBodyChange: handleBodyChange,
    onDraftWithAI: draftWithAI,
    onExecute: execute,
    onSelectedDraftChange: setSelectedDraft,
    onCountSelection: handleCountSelection,
    onCountChange: setCount,
    onFilterChange: handleFilterChange,
    onSlackChannelSelection: handleSlackChannelSelection,
    onChannelChange: handleChannelChange,
    onSearchBySelection: handleSearchBySelection,
    onQueryChange: handleQueryChange,
    onPipelineSelection: handlePipelineSelection,
    onPriorityChange: setPriority,
    onStatusChange: setStatus,
    onTargetTicketChange: handleTargetTicketChange,
    onNoteChange: handleNoteChange,
  };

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
          {isPromptlessAction ? "No prompt needed" : "Ticket-scoped"}
        </span>
      </div>
      <TicketChatActionFields
        state={actionFieldsState}
        handlers={actionFieldsHandlers}
      />
    </section>
  );
}
