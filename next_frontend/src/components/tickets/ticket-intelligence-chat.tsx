"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
  type ChangeEvent,
  type MouseEvent,
} from "react";

import {
  Bot,
  Check,
  Paperclip,
  Clock3,
  Copy,
  Loader2,
  MessageSquarePlus,
  Pencil,
  Send,
  Sparkles,
  Trash2,
  X,
  ExternalLink,
  Eye,
  RefreshCw,
} from "lucide-react";

import { toast } from "sonner";

import { filesApi, type KnowledgeFile } from "@/lib/api/services/files";

import {
  connectorsApi,
  type ConnectorConnection,
} from "@/lib/api/services/connectors";

import {
  automationRulesApi,
  type AutomationAction,
} from "@/lib/api/services/automations";

import {
  pendingActionsApi,
  type PendingAction,
} from "@/lib/api/services/pending-actions";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

import { Textarea } from "@/components/ui/textarea";
import { TicketChatActionForm } from "@/components/tickets/tool-actions/ticket-chat-action-form";
import { TicketToolCard } from "@/components/tickets/tool-actions/ticket-tool-card";

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import {
  ticketsApi,
  type TicketConversationMessage,
  type TicketConversationSummary,
} from "@/lib/api/services/tickets";

import {
  actionFieldLabel,
  actionProviderLabel,
  actionResultStatus,
  approvalEntries,
  approvalFieldLabel,
  approvalPreviewIssue,
  approvalValue,
  connectorToolLabel,
  friendlyActionLabel,
  isMeaningfulApprovalValue,
  normalizeConversations,
} from "@/components/tickets/ticket-chat-utils";

type Props = { ticketId: string; contactEmail?: string | null };

type DisplayAttachment = {
  id: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  ingestion_status?: string;
  download_url?: string | null;
  localStatus?: "processing" | "failed" | "completed";
};

type DisplayMessage = Omit<TicketConversationMessage, "attachments"> & {
  localStatus?: "failed";
  attachments?: DisplayAttachment[];
};

type ConfirmationAction =
  | { type: "delete"; conversationId: string }
  | { type: "clear"; conversationId: string }
  | null;

type MessageContextMenu = { x: number; y: number; content: string } | null;

function isInlineDraftPrompt(message: DisplayMessage): boolean {
  return (
    message.role === "user" &&
    /^Draft (?:email subject and body|internal note|Slack message|ticket subject and description) for the currently open support ticket\./i.test(
      message.content.trim(),
    )
  );
}

function isEmailDraftResponse(message: DisplayMessage): boolean {
  return (
    message.role === "assistant" &&
    /^\s*Subject:\s*.+\n+\s*Body:\s*/i.test(message.content)
  );
}
function actionFieldValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.map(actionFieldValue).join(", ");
  if (typeof value === "object")
    return Object.entries(value as Record<string, unknown>)
      .map(([k, v]) => `${actionFieldLabel(k)}: ${actionFieldValue(v)}`)
      .join(" · ");
  return String(value);
}

function decodeBase64Url(value: string): string {
  const compact = value
    .replace(/\s+/g, "")
    .replace(/-/g, "+")
    .replace(/_/g, "/");
  if (!compact || !/^[A-Za-z0-9+/]*={0,2}$/.test(compact)) return "";

  try {
    const padded = compact + "=".repeat((4 - (compact.length % 4)) % 4);
    const binary = atob(padded);
    const bytes = Uint8Array.from(binary, (character) =>
      character.charCodeAt(0),
    );
    const decoded = new TextDecoder("utf-8", { fatal: false }).decode(bytes);
    const printable = [...decoded].filter(
      (character) =>
        character === "\n" ||
        character === "\r" ||
        character === "\t" ||
        character >= " ",
    ).length;
    return decoded && printable / Math.max(decoded.length, 1) > 0.85
      ? decoded
      : "";
  } catch {
    return "";
  }
}

function cleanEmailText(value: string): string {
  return value
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<br\s*\/?>/gi, " ")
    .replace(/<\/(p|div|tr|li|h[1-6])>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;|&#160;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&#(\d+);/g, (_, code: string) =>
      String.fromCharCode(Number(code)),
    )
    .replace(/\s+/g, " ")
    .trim();
}

function decodeEmailText(value: string): string {
  // Plain strings are already decoded. Base64 is decoded only at Gmail MIME
  // `body.data` nodes, where the provider contract guarantees encoding.
  return cleanEmailText(value);
}

function emailBodyText(value: unknown, depth = 0): string {
  if (depth > 10 || value == null) return "";
  if (typeof value === "string") {
    const compact = value.replace(/\s+/g, "");
    if (compact.length > 32 && /^[A-Za-z0-9+/_=-]+$/.test(compact)) {
      const decoded = decodeBase64Url(compact);
      // Composio sometimes returns the encoded body directly instead of the
      // Gmail MIME payload.body.data object. Decode only when the result looks
      // like readable prose or HTML, avoiding accidental decoding of IDs.
      if (decoded && /\s|<\/?[a-z][^>]*>/i.test(decoded)) {
        return cleanEmailText(decoded);
      }
    }
    return decodeEmailText(value);
  }
  if (Array.isArray(value)) {
    const extracted = value
      .map((item) => emailBodyText(item, depth + 1))
      .filter(Boolean);
    return extracted.join(" ");
  }
  if (typeof value !== "object") return "";

  const record = value as Record<string, unknown>;
  const mimeType = String(
    record.mimeType || record.mime_type || "",
  ).toLowerCase();
  const body =
    record.body && typeof record.body === "object"
      ? (record.body as Record<string, unknown>)
      : null;

  // Gmail API payload parts store their content as Base64URL in body.data.
  if (body && typeof body.data === "string") {
    const decoded = decodeBase64Url(body.data);
    if (decoded) return cleanEmailText(decoded);
  }
  if (
    typeof record.data === "string" &&
    (mimeType.startsWith("text/") || record.attachmentId)
  ) {
    const decoded = decodeBase64Url(record.data);
    if (decoded) return cleanEmailText(decoded);
  }

  const parts = Array.isArray(record.parts) ? record.parts : [];
  if (parts.length) {
    const plainParts = parts.filter(
      (part) =>
        !!part &&
        typeof part === "object" &&
        String(
          (part as Record<string, unknown>).mimeType || "",
        ).toLowerCase() === "text/plain",
    );
    const htmlParts = parts.filter(
      (part) =>
        !!part &&
        typeof part === "object" &&
        String(
          (part as Record<string, unknown>).mimeType || "",
        ).toLowerCase() === "text/html",
    );
    const otherParts = parts.filter(
      (part) => !plainParts.includes(part) && !htmlParts.includes(part),
    );
    for (const group of [plainParts, htmlParts, otherParts]) {
      const text = emailBodyText(group, depth + 1);
      if (text) return text;
    }
  }

  for (const key of [
    "textBody",
    "text_body",
    "plain",
    "text",
    "snippet",
    "summary",
    "ai_summary",
  ]) {
    if (typeof record[key] === "string" && record[key].trim()) {
      return cleanEmailText(record[key] as string);
    }
  }
  for (const key of ["payload", "body", "content", "data", "html", "value"]) {
    if (record[key] != null) {
      const text = emailBodyText(record[key], depth + 1);
      if (text) return text;
    }
  }
  return "";
}

function createEmailSummary(value: string, maxLength = 260): string {
  const content = value
    .replace(/https?:\/\/\S+/gi, "")
    .replace(
      /\b(unsubscribe|manage preferences|view this email in your browser)\b[\s\S]*$/i,
      "",
    )
    .replace(
      /\b(on .*wrote:|-----original message-----|from: .*sent: .*to: .*subject:)[\s\S]*$/i,
      "",
    )
    .replace(/\s+/g, " ")
    .trim();
  if (!content) return "No readable email summary is available.";

  const sentences = content.match(/[^.!?]+[.!?]+(?:\s|$)/g) || [];
  const concise = sentences.slice(0, 2).join(" ").trim() || content;
  return concise.length > maxLength
    ? `${concise.slice(0, maxLength - 1).trimEnd()}…`
    : concise;
}

function emailSummary(row: Record<string, unknown>): string {
  const explicitSummary = [row.ai_summary, row.summary, row.purpose, row.topic]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  if (explicitSummary) return createEmailSummary(explicitSummary, 220);

  const snippet = [row.snippet, row.preview, row.body_preview]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  if (snippet) return createEmailSummary(snippet, 220);

  const body = emailBodyText(
    row.body ?? row.textBody ?? row.text_body ?? row.payload ?? row.content,
  );
  return body
    ? createEmailSummary(body, 220)
    : "No readable email summary is available.";
}

function slackMessageText(row: Record<string, unknown>): string {
  const candidates = [
    row.text,
    row.message,
    row.content,
    row.body,
    row.message_text,
  ];
  for (const candidate of candidates) {
    const text = emailBodyText(candidate);
    if (text) {
      return text
        .replace(/<@([A-Z0-9]+)>/g, "@$1")
        .replace(/<#([A-Z0-9]+)\|([^>]+)>/g, "#$2")
        .replace(/<((?:https?:\/\/)[^>|]+)(?:\|([^>]+))?>/g, "$2 ($1)")
        .replace(/\*([^*]+)\*/g, "$1")
        .replace(/_([^_]+)_/g, "$1")
        .replace(/~([^~]+)~/g, "$1")
        .replace(/\s+/g, " ")
        .trim();
    }
  }

  const blocks = row.blocks;
  if (Array.isArray(blocks)) {
    const text = blocks
      .map((block) => {
        if (!block || typeof block !== "object") return "";
        const record = block as Record<string, unknown>;
        return emailBodyText(record.text ?? record.elements ?? record.fields);
      })
      .filter(Boolean)
      .join(" ");
    if (text) return text;
  }
  return "";
}

function slackMessageSummary(row: Record<string, unknown>): string {
  const explicit = [row.ai_summary, row.summary, row.preview, row.snippet]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  const content = explicit || slackMessageText(row);
  return content
    ? createEmailSummary(content, 180)
    : "No message preview is available.";
}

function slackChannelSummary(row: Record<string, unknown>): string {
  const readText = (value: unknown): string => {
    if (typeof value === "string") return value.trim();
    if (!value || typeof value !== "object") return "";
    const record = value as Record<string, unknown>;
    for (const key of ["value", "text", "description", "purpose", "topic"]) {
      if (typeof record[key] === "string" && record[key].trim())
        return String(record[key]).trim();
    }
    return "";
  };

  const description =
    [
      readText(row.purpose),
      readText(row.description),
      readText(row.topic),
    ].find(Boolean) || "";
  return description
    ? createEmailSummary(description, 160)
    : "No channel description available.";
}

function hubSpotRecordProperties(
  row: Record<string, unknown>,
): Record<string, unknown> {
  const properties = row.properties;
  return properties &&
    typeof properties === "object" &&
    !Array.isArray(properties)
    ? (properties as Record<string, unknown>)
    : row;
}

function hubSpotText(record: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string" || typeof value === "number") {
      const text = String(value).trim();
      if (text) return text;
    }
  }
  return "";
}

function hubSpotDisplayDate(value: string): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function structuredResultRows(
  value: unknown,
  depth = 0,
): Array<Record<string, unknown>> {
  if (depth > 5 || value == null) return [];
  if (Array.isArray(value))
    return value.filter(
      (v): v is Record<string, unknown> => !!v && typeof v === "object",
    );
  if (typeof value !== "object") return [];
  const record = value as Record<string, unknown>;
  for (const key of [
    "messages",
    "emails",
    "channels",
    "tickets",
    "contacts",
    "results",
    "items",
    "records",
    "objects",
  ]) {
    if (Array.isArray(record[key]))
      return (record[key] as unknown[]).filter(
        (v): v is Record<string, unknown> => !!v && typeof v === "object",
      );
  }
  for (const key of ["data", "response", "result", "output"]) {
    const rows = structuredResultRows(record[key], depth + 1);
    if (rows.length) return rows;
  }
  return [];
}

export function TicketIntelligenceChat({ ticketId, contactEmail }: Props) {
  const [conversations, setConversations] = useState<
    TicketConversationSummary[]
  >([]);

  const [activeConversationId, setActiveConversationId] = useState<
    string | null
  >(null);

  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [selectedEmail, setSelectedEmail] = useState<{
    subject: string;
    sender: string;
    date: string;
    summary: string;
    url: string;
    kind?: "email" | "slack";
  } | null>(null);

  const [draft, setDraft] = useState("");

  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);

  const [connectedTools, setConnectedTools] = useState<ConnectorConnection[]>(
    [],
  );

  const [selectedToolId, setSelectedToolId] = useState("");
  const [toolPickerOpen, setToolPickerOpen] = useState(true);

  const resetToolMode = () => {
    setSelectedToolId("");
    setSelectedActionName("");
    setRevisionPendingActionId(null);
    setToolPickerOpen(false);
  };

  const [availableActions, setAvailableActions] = useState<AutomationAction[]>(
    [],
  );

  const [selectedActionName, setSelectedActionName] = useState("");
  const visibleActions = availableActions.filter(
    (action) => action.ticket_assistant === true,
  );
  const selectedAction = visibleActions.find(
    (action) => action.name === selectedActionName,
  );
  const [emailTo, setEmailTo] = useState("");
  const [emailCc, setEmailCc] = useState("");
  const [emailBcc, setEmailBcc] = useState("");

  const [pendingActions, setPendingActions] = useState<PendingAction[]>([]);

  const [actionBusy, setActionBusy] = useState<string | null>(null);

  const [revisionPendingActionId, setRevisionPendingActionId] = useState<
    string | null
  >(null);
  const [editingPendingActionId, setEditingPendingActionId] = useState<
    string | null
  >(null);
  const [editedPendingArguments, setEditedPendingArguments] = useState<
    Record<string, string>
  >({});
  const [aiRevisionActionId, setAiRevisionActionId] = useState<string | null>(
    null,
  );
  const [aiRevisionInstruction, setAiRevisionInstruction] = useState("");
  const [revisionAiBusyId, setRevisionAiBusyId] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const [loading, setLoading] = useState(true);

  const [loadingHistory, setLoadingHistory] = useState(false);

  const [sending, setSending] = useState(false);
  const [retryingExecutionId, setRetryingExecutionId] = useState<string | null>(
    null,
  );

  const [editingConversationId, setEditingConversationId] = useState<
    string | null
  >(null);

  const [editingTitle, setEditingTitle] = useState("");

  const [savingTitle, setSavingTitle] = useState(false);

  const [confirmation, setConfirmation] = useState<ConfirmationAction>(null);

  const [confirming, setConfirming] = useState(false);

  const [messageContextMenu, setMessageContextMenu] =
    useState<MessageContextMenu>(null);

  const [citationDrawerMessage, setCitationDrawerMessage] =
    useState<TicketConversationMessage | null>(null);

  const messageScrollRef = useRef<HTMLDivElement>(null);

  const renameInputRef = useRef<HTMLInputElement>(null);

  const openConversation = useCallback(
    async (id: string) => {
      setLoadingHistory(true);

      setMessageContextMenu(null);

      try {
        const result = await ticketsApi.conversation(ticketId, id);
        setActiveConversationId(result.id);
        setRevisionPendingActionId(null);
        setMessages(Array.isArray(result.messages) ? result.messages : []);

        const actions = await pendingActionsApi.list({
          status: "all",
          limit: 50,
          ticket_conversation_id: result.id,
        });

        setPendingActions(actions);
      } catch (error) {
        toast.error(
          error instanceof Error
            ? error.message
            : "Unable to open conversation.",
        );
      } finally {
        setLoadingHistory(false);
      }
    },

    [ticketId],
  );

  const loadHistory = useCallback(async () => {
    setLoading(true);

    try {
      const result = await ticketsApi.conversations(ticketId);

      const items = normalizeConversations(result);

      setConversations(items);

      if (items.length > 0) await openConversation(items[0].id);
      else {
        setActiveConversationId(null);

        setMessages([]);

        setPendingActions([]);
      }
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to load conversations.",
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId, openConversation]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  useEffect(() => {
    let active = true;

    connectorsApi

      .connections()

      .then(async ({ connections }) => {
        const general = (connections ?? []).filter(
          (item) => item.purpose === "general",
        );

        const verified = await Promise.all(
          general.map(async (item) => {
            try {
              return await connectorsApi.connectionStatus(item.id);
            } catch {
              return null;
            }
          }),
        );

        if (active)
          setConnectedTools(
            verified.filter((item): item is ConnectorConnection =>
              Boolean(item && item.status === "connected"),
            ),
          );
      })

      .catch(() => {
        if (active) setConnectedTools([]);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    const selected = connectedTools.find((item) => item.id === selectedToolId);
    setAvailableActions([]);
    setSelectedActionName("");
    if (!selected) return;

    automationRulesApi
      .ticketActions(selected.id)
      .then((result) => {
        if (active) setAvailableActions(result.actions);
      })
      .catch(() => {
        if (active) setAvailableActions([]);
      });

    return () => {
      active = false;
    };
  }, [connectedTools, selectedToolId]);

  useEffect(() => {
    if (!revisionPendingActionId) return;
    const revisionAction = pendingActions.find(
      (action) => action.id === revisionPendingActionId,
    );
    if (
      revisionAction &&
      availableActions.some(
        (action) => action.name === revisionAction.tool_name,
      )
    ) {
      setSelectedActionName(revisionAction.tool_name);
    }
  }, [availableActions, pendingActions, revisionPendingActionId]);

  useEffect(() => {
    const el = messageScrollRef.current;

    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, sending]);

  useEffect(() => {
    if (editingConversationId) renameInputRef.current?.focus();
  }, [editingConversationId]);

  useEffect(() => {
    if (!messageContextMenu) return;

    const close = () => setMessageContextMenu(null);

    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") close();
    };

    document.addEventListener("click", close);
    document.addEventListener("scroll", close, true);
    document.addEventListener("keydown", onKeyDown);

    return () => {
      document.removeEventListener("click", close);
      document.removeEventListener("scroll", close, true);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [messageContextMenu]);

  const newConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setPendingActions([]);
    setRevisionPendingActionId(null);
    setDraft("");
    setEditingConversationId(null);
  };

  const beginRename = (conversation: TicketConversationSummary) => {
    setEditingConversationId(conversation.id);
    setEditingTitle(conversation.title || "Ticket investigation");
  };

  const cancelRename = () => {
    setEditingConversationId(null);
    setEditingTitle("");
  };

  const saveRename = async (conversationId: string) => {
    const title = editingTitle.trim();

    if (!title) {
      toast.error("Conversation title cannot be empty.");
      return;
    }

    setSavingTitle(true);

    try {
      await ticketsApi.renameConversation(ticketId, conversationId, title);

      setConversations((current) =>
        current.map((item) =>
          item.id === conversationId ? { ...item, title } : item,
        ),
      );

      cancelRename();

      toast.success("Conversation renamed.");
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to rename conversation.",
      );
    } finally {
      setSavingTitle(false);
    }
  };

  const handleRenameKeyDown = (
    event: KeyboardEvent<HTMLInputElement>,

    conversationId: string,
  ) => {
    if (event.key === "Enter") {
      event.preventDefault();

      void saveRename(conversationId);
    } else if (event.key === "Escape") {
      event.preventDefault();

      cancelRename();
    }
  };

  const runConfirmation = async () => {
    if (!confirmation) return;

    setConfirming(true);

    try {
      if (confirmation.type === "delete") {
        await ticketsApi.deleteConversation(
          ticketId,

          confirmation.conversationId,
        );

        if (activeConversationId === confirmation.conversationId) {
          setActiveConversationId(null);
          setMessages([]);
          setPendingActions([]);
        }

        setConversations((current) =>
          current.filter((item) => item.id !== confirmation.conversationId),
        );

        toast.success("Conversation deleted.");
      } else {
        await ticketsApi.clearConversation(
          ticketId,
          confirmation.conversationId,
        );

        if (activeConversationId === confirmation.conversationId) {
          setMessages([]);
          setPendingActions([]);
        }
        toast.success("Conversation messages cleared.");
      }

      setConfirmation(null);
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to complete this action.",
      );
    } finally {
      setConfirming(false);
    }
  };

  const sendMessage = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const content = draft.trim();

    if ((!content && selectedFiles.length === 0) || sending) return;

    const hasAttachments = selectedFiles.length > 0;
    const revisionAction = revisionPendingActionId
      ? pendingActions.find((action) => action.id === revisionPendingActionId)
      : undefined;
    const effectiveToolId = hasAttachments
      ? null
      : revisionAction?.connector_connection_id || selectedToolId;
    const effectiveActionName = hasAttachments
      ? null
      : revisionAction?.tool_name || selectedActionName;

    if (effectiveToolId && !effectiveActionName) {
      toast.error("Select an action for the connected tool.");

      return;
    }

    const isGmailSend =
      effectiveActionName?.toUpperCase() === "GMAIL_SEND_EMAIL";
    const splitEmails = (value: string) =>
      value
        .split(/[;,\s]+/)
        .map((item) => item.trim())
        .filter(Boolean);
    const emailComposition =
      isGmailSend && !revisionAction
        ? {
            to: splitEmails(emailTo),
            cc: splitEmails(emailCc),
            bcc: splitEmails(emailBcc),
            subject: "",
            body: "",
          }
        : null;
    if (
      isGmailSend &&
      !revisionAction &&
      !(emailComposition?.to ?? []).length
    ) {
      toast.error("Enter at least one recipient in the To field.");
      return;
    }

    if (
      isGmailSend &&
      !revisionAction &&
      [
        ...(emailComposition?.to ?? []),
        ...(emailComposition?.cc ?? []),
        ...(emailComposition?.bcc ?? []),
      ].some((address) => !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(address))
    ) {
      toast.error("Enter valid email addresses in the recipient fields.");
      return;
    }

    const optimisticId = `optimistic-${Date.now()}`;

    const timestamp = new Date().toISOString();
    const selectedConnection = effectiveToolId
      ? connectedTools.find((connection) => connection.id === effectiveToolId)
      : undefined;
    const optimisticToolSelection =
      selectedConnection && effectiveActionName
        ? {
            connection_id: selectedConnection.id,
            provider: selectedConnection.provider,
            action_name: effectiveActionName,
          }
        : null;

    const filesToUpload = [...selectedFiles];
    const attachmentPrompt =
      content ||
      "Analyze the attached file and explain its relevance to this ticket.";

    setMessages((current) => [
      ...current,
      {
        id: optimisticId,
        role: "user",
        content: attachmentPrompt,
        citations: [],
        tool_selection: optimisticToolSelection,
        created_at: timestamp,
        attachments: filesToUpload.map((file, index) => ({
          id: `local-${optimisticId}-${index}`,
          original_filename: file.name,
          content_type: file.type || "application/octet-stream",
          size_bytes: file.size,
          localStatus: "processing",
        })),
      },
    ]);

    setDraft("");
    setSelectedFiles([]);
    if (fileInputRef.current) fileInputRef.current.value = "";
    setSending(true);

    try {
      let conversationId = activeConversationId;

      if (!conversationId) {
        const created = await ticketsApi.createConversation(ticketId);

        conversationId = created.id;

        setActiveConversationId(conversationId);
      }

      const uploadedFiles: KnowledgeFile[] = [];

      for (const [fileIndex, file] of filesToUpload.entries()) {
        const form = new FormData();

        form.append("file", file);

        form.append("scope", "ticket");

        form.append("ticket_id", ticketId);

        form.append("ticket_conversation_id", conversationId);

        const uploaded = await filesApi.upload(form);

        uploadedFiles.push(uploaded);
        setMessages((current) =>
          current.map((message) =>
            message.id !== optimisticId
              ? message
              : {
                  ...message,
                  attachments: (message.attachments || []).map(
                    (attachment, index) =>
                      index === fileIndex
                        ? {
                            ...uploaded,
                            localStatus: "processing" as const,
                          }
                        : attachment,
                  ),
                },
          ),
        );

        await filesApi.ingest(uploaded.id, {
          scope: "ticket",

          ticket_id: ticketId,

          ticket_conversation_id: conversationId,
        });

        let ingestion = uploaded.ingestion_status;

        for (
          let attempt = 0;
          attempt < 180 && ingestion !== "completed" && ingestion !== "failed";
          attempt++
        ) {
          await new Promise((resolve) => window.setTimeout(resolve, 1000));

          const current = await filesApi.detail(uploaded.id, {
            scope: "ticket",

            ticket_id: ticketId,

            ticket_conversation_id: conversationId,
          });

          ingestion = current.ingestion_status;
        }

        if (ingestion !== "completed") {
          throw new Error(
            `Could not index ${uploaded.original_filename}. Check the file status and retry.`,
          );
        }

        setMessages((current) =>
          current.map((message) =>
            message.id !== optimisticId
              ? message
              : {
                  ...message,
                  attachments: (message.attachments || []).map((attachment) =>
                    attachment.id === uploaded.id
                      ? {
                          ...attachment,
                          localStatus: "completed" as const,
                          ingestion_status: "completed",
                        }
                      : attachment,
                  ),
                },
          ),
        );
      }

      const queued = await ticketsApi.chat(
        ticketId,

        content ||
          "Analyze the attached file and explain its relevance to this ticket.",

        conversationId,

        uploadedFiles.map((file) => file.id),

        effectiveToolId,

        effectiveActionName,
        emailComposition,
        revisionAction?.id ?? null,
      );

      if (revisionAction) {
        setSelectedToolId(effectiveToolId || "");
        setSelectedActionName(effectiveActionName || "");
      } else {
        setSelectedToolId("");
        setSelectedActionName("");
      }
      setRevisionPendingActionId(null);
      if (isGmailSend && !revisionAction) {
        setEmailTo("");
        setEmailCc("");
        setEmailBcc("");
      }

      if (fileInputRef.current) fileInputRef.current.value = "";

      setActiveConversationId(queued.conversation_id);

      const history = await ticketsApi.conversations(ticketId);

      setConversations(normalizeConversations(history));

      let state: "queued" | "running" | "completed" | "failed" =
        queued.status as "queued" | "running" | "completed" | "failed";

      let pendingAction: PendingAction | null = null;

      for (
        let attempt = 0;
        attempt < 180 && state !== "completed" && state !== "failed";
        attempt++
      ) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));

        const status = await ticketsApi.chatExecution(
          ticketId,

          queued.execution_id,
        );

        state = status.status;

        if (status.pending_action) {
          pendingAction = status.pending_action as PendingAction;
        }
      }

      if (pendingAction) {
        setPendingActions((current) => [
          pendingAction!,

          ...current.filter((item) => item.id !== pendingAction!.id),
        ]);
      }

      if (state !== "completed") {
        throw new Error(
          "Ticket assistant generation failed or timed out. Your message is saved; you can retry.",
        );
      }

      const conversation = await ticketsApi.conversation(
        ticketId,

        queued.conversation_id,
      );

      setMessages(conversation.messages || []);

      const updatedHistory = await ticketsApi.conversations(ticketId);

      setConversations(normalizeConversations(updatedHistory));
    } catch (error) {
      setMessages((current) =>
        current.map((message) =>
          message.id === optimisticId
            ? {
                ...message,
                localStatus: "failed",
                attachments: message.attachments?.map((attachment) => ({
                  ...attachment,
                  localStatus: "failed",
                })),
              }
            : message,
        ),
      );

      setDraft(content);

      toast.error(
        error instanceof Error ? error.message : "Unable to send message.",
      );
    } finally {
      setSending(false);
    }
  };

  const retryFailedToolOperation = async (executionId: string) => {
    if (retryingExecutionId) return;
    setRetryingExecutionId(executionId);
    try {
      const queued = await ticketsApi.retryChatExecution(ticketId, executionId);
      let state: "queued" | "running" | "completed" | "failed" = queued.status;
      for (
        let attempt = 0;
        attempt < 180 && state !== "completed" && state !== "failed";
        attempt++
      ) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const execution = await ticketsApi.chatExecution(
          ticketId,
          queued.execution_id,
        );
        state = execution.status;
      }
      if (state !== "completed") {
        throw new Error(
          "The selected tool operation could not be retried. Please try again.",
        );
      }
      const conversation = await ticketsApi.conversation(
        ticketId,
        queued.conversation_id,
      );
      setMessages(conversation.messages || []);
      const history = await ticketsApi.conversations(ticketId);
      setConversations(normalizeConversations(history));
      toast.success("Tool operation retried.");
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "The selected tool operation could not be retried. Please try again.",
      );
      if (activeConversationId) {
        try {
          const conversation = await ticketsApi.conversation(
            ticketId,
            activeConversationId,
          );
          setMessages(conversation.messages || []);
        } catch {
          // Keep the current transcript if refreshing it also fails.
        }
      }
    } finally {
      setRetryingExecutionId(null);
    }
  };

  const retryPendingActionWithAI = async (action: PendingAction) => {
    const instruction = aiRevisionInstruction.trim();
    if (!instruction || revisionAiBusyId) return;
    if (!activeConversationId) {
      toast.error("Open the ticket conversation before revising this action.");
      return;
    }

    const currentPayload = approvalEntries(action.arguments || {})
      .map(
        ([key, value]) => `${approvalFieldLabel(key)}: ${approvalValue(value)}`,
      )
      .join("\n");
    const revisionMessage =
      `Please revise this ${action.provider} action (${action.tool_name}) before I approve it. ` +
      `Current proposed details:\n${currentPayload}\n\nMy requested changes: ${instruction}`;

    setRevisionAiBusyId(action.id);
    try {
      const queued = await ticketsApi.chat(
        ticketId,
        revisionMessage,
        activeConversationId,
        [],
        action.connector_connection_id,
        action.tool_name,
        null,
        action.id,
      );

      let status: "queued" | "running" | "completed" | "failed" = queued.status;
      for (
        let attempt = 0;
        attempt < 180 && status !== "completed" && status !== "failed";
        attempt++
      ) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const execution = await ticketsApi.chatExecution(
          ticketId,
          queued.execution_id,
        );
        status = execution.status;
        if (status === "failed") {
          throw new Error(
            execution.error || "The AI could not revise this approval.",
          );
        }
      }

      if (status !== "completed") {
        throw new Error(
          "The AI revision timed out. The existing approval was not changed.",
        );
      }

      const actions = await pendingActionsApi.list({
        status: "all",
        limit: 100,
        ticket_conversation_id: queued.conversation_id,
      });
      const updatedAction = actions.find((item) => item.id === action.id);
      if (!updatedAction) {
        throw new Error(
          "The revised approval could not be found. Refresh the conversation.",
        );
      }
      if (updatedAction.arguments_sha256 === action.arguments_sha256) {
        throw new Error(
          "The AI did not produce any changes. Refine your instructions and retry.",
        );
      }

      setPendingActions((current) => [
        updatedAction,
        ...current.filter((item) => item.id !== updatedAction.id),
      ]);
      // Keep the conversation transcript unchanged. The revised payload is
      // reflected directly in this existing approval card.
      setAiRevisionActionId(null);
      setAiRevisionInstruction("");
      toast.success(
        "Approval updated. Review the revised content before approving.",
      );
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to revise this approval.",
      );
    } finally {
      setRevisionAiBusyId(null);
    }
  };

  const copyMessage = async () => {
    if (!messageContextMenu) return;

    try {
      await navigator.clipboard.writeText(messageContextMenu.content);

      toast.success("Message copied.");
    } catch {
      toast.error("Unable to copy message. Check clipboard permissions.");
    } finally {
      setMessageContextMenu(null);
    }
  };

  const handleExportConversation = () => {
    const title =
      conversations.find(
        (conversation) => conversation.id === activeConversationId,
      )?.title || "Ticket conversation";
    const escapeHtml = (value: string) =>
      value.replace(
        /[&<>"']/g,
        (character) =>
          ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;",
          })[character]!,
      );
    const transcript = messages
      .map(
        (message) =>
          `<p class="user">${message.role === "user" ? "You" : "Assistant"}</p><div class="assistant">${escapeHtml(message.content)}</div>`,
      )
      .join("");
    const html = `<!doctype html><html><head><title>${escapeHtml(title)}</title><style>body{font:14px Arial;padding:32px;color:#111}h1{font-size:22px}.user{font-weight:bold;margin-top:20px}.assistant{margin:8px 0 20px;white-space:pre-wrap;line-height:1.6}</style></head><body><h1>${escapeHtml(title)}</h1>${transcript}</body></html>`;
    const printWindow = window.open("", "_blank");
    if (!printWindow) {
      toast.error("Allow pop-ups to export this conversation.");
      return;
    }
    printWindow.document.write(html);
    printWindow.document.close();
    printWindow.focus();
    printWindow.print();
  };

  const handleFileSelection = (event: ChangeEvent<HTMLInputElement>) => {
    const incoming = Array.from(event.target.files ?? []);
    if (incoming.length === 0) return;
    setSelectedToolId("");
    setSelectedActionName("");
    setSelectedFiles((current) => [...current, ...incoming].slice(0, 10));
    event.target.value = "";
  };

  const handleAttachClick = () => fileInputRef.current?.click();
  const handleMessageMenuClick = (event: MouseEvent<HTMLDivElement>) =>
    event.stopPropagation();
  const handleConfirmationBackdropMouseDown = (
    event: MouseEvent<HTMLDivElement>,
  ) => {
    if (event.target === event.currentTarget && !confirming)
      setConfirmation(null);
  };
  const handleCitationDrawerOpenChange = (open: boolean) => {
    if (!open) setCitationDrawerMessage(null);
  };
  const handleCloseConfirmation = () => setConfirmation(null);
  const handleCopyMessage = () => void copyMessage();
  const handleRunConfirmation = () => void runConfirmation();

  return (
    <section className="grid h-full min-h-0 min-w-0 grid-cols-[minmax(0,1fr)] grid-rows-[auto_minmax(0,1fr)] gap-3 overflow-hidden md:grid-cols-[216px_minmax(0,1fr)] md:grid-rows-1">
      <aside className="max-h-36 min-h-0 overflow-y-auto rounded-2xl border border-border/80 bg-card/80 p-3 shadow-sm md:max-h-none">
        <div className="flex items-center justify-between gap-2 px-1 py-1">
          <div>
            <h2 className="text-sm font-semibold">Conversations</h2>

            <p className="text-xs text-muted-foreground">
              For this ticket only
            </p>
          </div>

          <Button
            size="icon"
            variant="outline"
            aria-label="New conversation"
            onClick={newConversation}
          >
            <MessageSquarePlus className="h-4 w-4" />
          </Button>
        </div>

        <div className="mt-3 space-y-1">
          {loading ? (
            <p className="px-2 py-3 text-xs text-muted-foreground">
              Loading history…
            </p>
          ) : conversations.length === 0 ? (
            <p className="px-2 py-3 text-xs text-muted-foreground">
              No previous conversations.
            </p>
          ) : (
            conversations.map((conversation) => {
              const active = activeConversationId === conversation.id;

              const editing = editingConversationId === conversation.id;

              return (
                <div
                  key={conversation.id}
                  className={`group flex min-w-0 items-center gap-1 rounded-xl border px-2 py-2 transition-colors ${active ? "border-primary/20 bg-primary/5 shadow-sm" : "border-transparent hover:border-border/70 hover:bg-muted/60"}`}
                >
                  {editing ? (
                    <input
                      ref={renameInputRef}
                      value={editingTitle}
                      onChange={(event) => setEditingTitle(event.target.value)}
                      onKeyDown={(event) =>
                        handleRenameKeyDown(event, conversation.id)
                      }
                      maxLength={160}
                      aria-label="Conversation title"
                      className="min-w-0 flex-1 rounded border bg-background px-2 py-2 text-sm outline-none focus:ring-2 focus:ring-ring"
                    />
                  ) : (
                    <button
                      type="button"
                      onClick={() => void openConversation(conversation.id)}
                      className="min-w-0 flex-1 rounded-md px-1 py-1 text-left"
                    >
                      <span className="block truncate text-sm font-medium">
                        {conversation.title || "Ticket investigation"}
                      </span>

                      <span className="mt-1 flex items-center gap-1 text-[11px] text-muted-foreground">
                        <Clock3 className="h-3 w-3" />

                        {new Date(conversation.updated_at).toLocaleDateString()}
                      </span>
                    </button>
                  )}

                  <div className="flex shrink-0 items-center gap-0.5">
                    {editing ? (
                      <>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7"
                          aria-label="Save conversation title"
                          disabled={savingTitle}
                          onClick={() => void saveRename(conversation.id)}
                        >
                          {savingTitle ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Check className="h-3.5 w-3.5" />
                          )}
                        </Button>

                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7"
                          aria-label="Cancel rename"
                          disabled={savingTitle}
                          onClick={cancelRename}
                        >
                          <X className="h-3.5 w-3.5" />
                        </Button>
                      </>
                    ) : (
                      <>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7 opacity-70 hover:opacity-100 xl:opacity-0 xl:group-hover:opacity-100"
                          aria-label="Rename conversation"
                          onClick={() => beginRename(conversation)}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>

                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7 text-destructive opacity-70 hover:bg-destructive/10 hover:text-destructive xl:opacity-0 xl:group-hover:opacity-100"
                          aria-label="Delete conversation"
                          onClick={() =>
                            setConfirmation({
                              type: "delete",

                              conversationId: conversation.id,
                            })
                          }
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </aside>

      <div className="relative flex h-full min-h-0 min-w-0 flex-col overflow-hidden rounded-2xl border border-border/80 bg-card shadow-sm">
        <header className="flex items-center gap-3 border-b border-border/80 bg-card/90 px-4 py-3.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/10 ring-1 ring-primary/10">
            <Bot className="h-4 w-4 text-primary" />
          </div>

          <div>
            <h2 className="text-sm font-semibold">Ticket Assistant</h2>

            <p className="text-xs text-muted-foreground">
              Investigates this ticket using its details and relevant support
              knowledge.
            </p>
          </div>

          <div className="ml-auto flex items-center gap-1">
            {activeConversationId && (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setConfirmation({
                      type: "clear",

                      conversationId: activeConversationId,
                    })
                  }
                >
                  Clear
                </Button>

                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleExportConversation}
                >
                  Export PDF
                </Button>
              </>
            )}

            {loadingHistory && (
              <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
            )}
          </div>
        </header>

        <div
          ref={messageScrollRef}
          className="min-h-0 flex-1 space-y-5 overflow-y-auto overscroll-contain bg-background/30 p-4 sm:p-6"
        >
          {messages.length === 0 && (
            <div className="mx-auto flex max-w-md flex-col items-center py-16 text-center">
              <div className="rounded-2xl bg-primary/10 p-3">
                <Sparkles className="h-5 w-5 text-primary" />
              </div>

              <h3 className="mt-4 text-sm font-semibold">
                What would you like to investigate?
              </h3>

              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                Ask about the complaint, ticket history, triage decision,
                applicable support policy, or how to respond to the customer.
              </p>

              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {[
                  "Summarize the customer's issue",

                  "Why was this ticket routed to this team?",

                  "What support policy applies?",

                  "What follow-up questions should I ask the customer?",

                  "What should I tell the internal team to move this forward?",
                ].map((question) => (
                  <button
                    key={question}
                    type="button"
                    onClick={() => setDraft(question)}
                    className="rounded-full border px-3 py-1.5 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
                  >
                    {question}
                  </button>
                ))}
              </div>
            </div>
          )}

          {(() => {
            // Each pending action belongs to the exact user message that
            // initiated it. Do not attach every conversation action to every
            // assistant approval instruction.
            const approvalActionsByMessageId = new Map<
              string,
              PendingAction[]
            >();
            const claimedOriginMessageIds = new Set<string>();
            const approvalInstructionPattern =
              /approval\\s+(?:is\\s+)?required|review\\s+the\\s+pending\\s+action|this action needs your approval/i;

            messages.forEach((candidate, candidateIndex) => {
              if (
                candidate.role !== "assistant" ||
                !approvalInstructionPattern.test(candidate.content)
              ) {
                return;
              }

              const originatingUserMessage = messages
                .slice(0, candidateIndex)
                .reverse()
                .find((item) => item.role === "user");

              if (!originatingUserMessage) return;

              const originMessageId = originatingUserMessage.id;
              if (claimedOriginMessageIds.has(originMessageId)) return;
              claimedOriginMessageIds.add(originMessageId);

              const matchingActions = pendingActions.filter(
                (action) =>
                  action.ticket_conversation_id === activeConversationId &&
                  action.ticket_origin_message_id === originMessageId,
              );

              if (matchingActions.length > 0) {
                approvalActionsByMessageId.set(candidate.id, matchingActions);
              }
            });

            // Legacy actions without an origin ID are shown once, not on
            // every approval instruction in the conversation.
            const legacyActions = pendingActions.filter(
              (action) =>
                action.ticket_conversation_id === activeConversationId &&
                !action.ticket_origin_message_id,
            );
            if (legacyActions.length > 0) {
              const firstApprovalMessage = messages.find(
                (candidate) =>
                  candidate.role === "assistant" &&
                  approvalInstructionPattern.test(candidate.content),
              );
              if (firstApprovalMessage) {
                const existing =
                  approvalActionsByMessageId.get(firstApprovalMessage.id) || [];
                approvalActionsByMessageId.set(firstApprovalMessage.id, [
                  ...existing,
                  ...legacyActions,
                ]);
              }
            }

            // Render each conversation turn independently. Structured provider
            // submissions and results share TicketToolCard; normal chat turns
            // retain the compact user/assistant bubble treatment.
            return messages.map((message) => {
              // AI drafting is an inline form-assist operation, not a chat turn.
              // Keep its content out of the transcript; the final submitted
              // values are shown in the user-side action card instead.
              const messageIndex = messages.findIndex(
                (item) => item.id === message.id,
              );
              const isInlineDraftResponse =
                message.role === "assistant" &&
                messageIndex > 0 &&
                isInlineDraftPrompt(messages[messageIndex - 1]);

              if (
                isInlineDraftPrompt(message) ||
                isEmailDraftResponse(message) ||
                isInlineDraftResponse
              ) {
                return null;
              }
              const relatedActions =
                approvalActionsByMessageId.get(message.id) || [];
              const relatedPendingActions = relatedActions.filter(
                (action) => action.status === "pending_approval",
              );
              const hideApprovalInstruction = relatedActions.length > 0;

              return (
                <div
                  key={message.id}
                  className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {message.role !== "user" && (
                    <div className="mb-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-primary/15 bg-primary/10 text-primary shadow-sm">
                      <Bot className="h-4 w-4" aria-hidden="true" />
                    </div>
                  )}
                  <div
                    onContextMenu={(event) => {
                      event.preventDefault();

                      setMessageContextMenu({
                        x: Math.min(event.clientX, window.innerWidth - 180),

                        y: Math.min(event.clientY, window.innerHeight - 70),

                        content: message.content,
                      });
                    }}
                    className={
                      hideApprovalInstruction
                        ? "w-full min-w-0"
                        : message.tool_selection?.structured_form
                          ? "w-full min-w-0 max-w-[min(88%,560px)]"
                          : `max-w-[min(82%,720px)] min-w-0 select-text rounded-2xl px-4 py-3 shadow-sm ${message.role === "user" ? "rounded-br-md bg-primary text-primary-foreground" : "rounded-bl-md border border-border/70 bg-card text-card-foreground"}`
                    }
                  >
                    {message.content &&
                      !hideApprovalInstruction &&
                      !message.tool_selection?.structured_form && (
                        <p className="whitespace-pre-wrap text-[13px] leading-6 sm:text-sm">
                          {message.content}
                        </p>
                      )}
                    {message.tool_selection?.structured_form &&
                      message.role === "user" && (
                        <div className="mt-3 min-w-[240px] max-w-full">
                          <TicketToolCard
                            provider={actionProviderLabel(
                              message.tool_selection.action_name,
                            )}
                            title={friendlyActionLabel(
                              message.tool_selection.action_name,
                              Boolean(
                                message.tool_selection.structured_action_result,
                              ),
                            )}
                            compact
                          >
                            <div className="space-y-2 text-xs">
                              {Object.entries(
                                message.tool_selection.arguments || {},
                              )
                                .filter(
                                  ([key]) =>
                                    !["max_results", "limit"].includes(key),
                                )
                                .map(([key, value]) => (
                                  <div
                                    key={key}
                                    className="grid grid-cols-[76px_minmax(0,1fr)] gap-2"
                                  >
                                    <span className="text-muted-foreground">
                                      {actionFieldLabel(key)}
                                    </span>
                                    <span className="whitespace-pre-wrap break-words">
                                      {actionFieldValue(value)}
                                    </span>
                                  </div>
                                ))}
                            </div>
                            {(() => {
                              const messageIndex = messages.findIndex(
                                (item) => item.id === message.id,
                              );
                              const draftSourceMessage = messages
                                .slice(0, messageIndex)
                                .reverse()
                                .find(isEmailDraftResponse);
                              const sources = (
                                message.citations?.length
                                  ? message.citations
                                  : draftSourceMessage?.citations || []
                              ).filter((citation) => citation.url);
                              return sources.length > 0 ? (
                                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-border/70 pt-2">
                                  <span className="mr-1 text-[10px] font-medium text-muted-foreground">
                                    Sources
                                  </span>
                                  {sources.map((citation, index) => (
                                    <a
                                      key={`${citation.url}-${index}`}
                                      href={citation.url!}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      title={
                                        citation.title ||
                                        `Open source ${index + 1}`
                                      }
                                      aria-label={
                                        citation.title ||
                                        `Open source ${index + 1}`
                                      }
                                      className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-border bg-muted/40 text-muted-foreground transition-colors hover:bg-primary-foreground/20"
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" />
                                    </a>
                                  ))}
                                </div>
                              ) : null;
                            })()}
                          </TicketToolCard>
                        </div>
                      )}
                    {message.tool_selection?.structured_action_result && (
                      <div className="mt-3 w-full min-w-0 max-w-2xl">
                        <TicketToolCard
                          provider={actionProviderLabel(
                            message.tool_selection.action_name,
                          )}
                          title={friendlyActionLabel(
                            message.tool_selection.action_name,
                            true,
                          )}
                          status={
                            message.tool_selection.structured_action_error
                              ? "failed"
                              : actionResultStatus(
                                  message.tool_selection.action_name,
                                )
                          }
                          meta={
                            /FETCH|SEARCH|LIST|GET|READ/.test(
                              message.tool_selection.action_name.toUpperCase(),
                            )
                              ? `${structuredResultRows(message.tool_selection.result).length} results`
                              : undefined
                          }
                          expandable={/FETCH|SEARCH|LIST|GET|READ/.test(
                            message.tool_selection.action_name.toUpperCase(),
                          )}
                          preview={(() => {
                            const first = structuredResultRows(
                              message.tool_selection?.result,
                            )[0];
                            if (!first)
                              return "No matching records were returned.";
                            return String(
                              first.subject ||
                                first.name ||
                                first.title ||
                                first.text ||
                                first.body ||
                                "Results are ready to review.",
                            ).slice(0, 150);
                          })()}
                          compact
                        >
                          {(() => {
                            const rows = structuredResultRows(
                              message.tool_selection?.result,
                            );
                            const actionName = String(
                              message.tool_selection?.action_name || "",
                            ).toUpperCase();
                            if (actionName === "SLACK_LIST_CONVERSATIONS") {
                              return (
                                <div className="space-y-3">
                                  <div>
                                    <p className="text-xs font-semibold">
                                      Channels
                                    </p>
                                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                                      {rows.length}{" "}
                                      {rows.length === 1
                                        ? "channel"
                                        : "channels"}{" "}
                                      fetched
                                    </p>
                                  </div>
                                  {rows.length ? (
                                    <div className="space-y-2">
                                      {rows.map((row, index) => {
                                        const name = String(
                                          row.name ||
                                            row.channel_name ||
                                            row.display_name ||
                                            `Channel ${index + 1}`,
                                        );
                                        const members =
                                          row.num_members ??
                                          row.member_count ??
                                          row.members_count;
                                        return (
                                          <article
                                            key={String(
                                              row.id || row.channel_id || name,
                                            )}
                                            className="rounded-lg border border-border bg-card px-3 py-2.5"
                                          >
                                            <div className="flex items-center justify-between gap-2">
                                              <p className="truncate text-sm font-semibold">
                                                #{name.replace(/^#/, "")}
                                              </p>
                                              {members != null && (
                                                <span className="shrink-0 text-[10px] text-muted-foreground">
                                                  {String(members)} members
                                                </span>
                                              )}
                                            </div>
                                            <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted-foreground">
                                              {slackChannelSummary(row)}
                                            </p>
                                          </article>
                                        );
                                      })}
                                    </div>
                                  ) : (
                                    <p className="text-xs text-muted-foreground">
                                      No Slack channels were returned.
                                    </p>
                                  )}
                                </div>
                              );
                            }
                            const isHubSpotTicketSearch =
                              actionName === "HUBSPOT_SEARCH_TICKETS";
                            const isHubSpotContactSearch =
                              actionName ===
                              "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA";
                            if (
                              isHubSpotTicketSearch ||
                              isHubSpotContactSearch
                            ) {
                              return rows.length ? (
                                <div className="space-y-2.5">
                                  <div className="flex items-center justify-between gap-2">
                                    <p className="text-xs font-semibold">
                                      {isHubSpotTicketSearch
                                        ? "Matching tickets"
                                        : "Matching contacts"}
                                    </p>
                                    <span className="text-[11px] text-muted-foreground">
                                      {rows.length} found
                                    </span>
                                  </div>
                                  {rows.slice(0, 10).map((row, index) => {
                                    const properties =
                                      hubSpotRecordProperties(row);
                                    const recordId =
                                      hubSpotText(row, [
                                        "id",
                                        "objectId",
                                        "hs_object_id",
                                      ]) ||
                                      hubSpotText(properties, [
                                        "hs_object_id",
                                        "id",
                                      ]);
                                    if (isHubSpotTicketSearch) {
                                      const subject =
                                        hubSpotText(properties, [
                                          "subject",
                                          "hs_ticket_subject",
                                        ]) || `Ticket ${recordId || index + 1}`;
                                      const description = hubSpotText(
                                        properties,
                                        [
                                          "content",
                                          "description",
                                          "hs_ticket_description",
                                        ],
                                      );
                                      const status = hubSpotText(properties, [
                                        "hs_pipeline_stage",
                                        "status",
                                        "hs_ticket_status",
                                      ]);
                                      const priority = hubSpotText(properties, [
                                        "hs_ticket_priority",
                                        "priority",
                                      ]);
                                      const category = hubSpotText(properties, [
                                        "hs_ticket_category",
                                        "category",
                                      ]);
                                      const created = hubSpotDisplayDate(
                                        hubSpotText(row, [
                                          "createdAt",
                                          "created_at",
                                        ]) ||
                                          hubSpotText(properties, [
                                            "createdate",
                                            "created_at",
                                          ]),
                                      );
                                      const updated = hubSpotDisplayDate(
                                        hubSpotText(row, [
                                          "updatedAt",
                                          "updated_at",
                                        ]) ||
                                          hubSpotText(properties, [
                                            "hs_lastmodifieddate",
                                            "updated_at",
                                          ]),
                                      );
                                      return (
                                        <article
                                          key={recordId || index}
                                          className="rounded-xl border border-border bg-card p-3"
                                        >
                                          <div className="flex items-start justify-between gap-3">
                                            <div className="min-w-0">
                                              <p className="text-sm font-semibold leading-5">
                                                {subject}
                                              </p>
                                              {recordId && (
                                                <p className="mt-1 text-[11px] text-muted-foreground">
                                                  Ticket ID: {recordId}
                                                </p>
                                              )}
                                            </div>
                                            {priority && (
                                              <span className="shrink-0 rounded-full bg-muted px-2 py-1 text-[10px] font-medium capitalize">
                                                {priority.replace(/_/g, " ")}
                                              </span>
                                            )}
                                          </div>
                                          {description && (
                                            <p className="mt-2 line-clamp-3 text-xs leading-5 text-muted-foreground">
                                              {createEmailSummary(
                                                description,
                                                220,
                                              )}
                                            </p>
                                          )}
                                          <div className="mt-2 flex flex-wrap gap-1.5">
                                            {status && (
                                              <span className="rounded-md border border-border px-2 py-1 text-[10px] text-muted-foreground">
                                                Status:{" "}
                                                {status.replace(/_/g, " ")}
                                              </span>
                                            )}
                                            {category && (
                                              <span className="rounded-md border border-border px-2 py-1 text-[10px] text-muted-foreground">
                                                Category:{" "}
                                                {category.replace(/_/g, " ")}
                                              </span>
                                            )}
                                          </div>
                                          {(created || updated) && (
                                            <p className="mt-2 text-[10px] text-muted-foreground">
                                              {updated
                                                ? `Updated ${updated}`
                                                : `Created ${created}`}
                                            </p>
                                          )}
                                        </article>
                                      );
                                    }
                                    const firstName = hubSpotText(properties, [
                                      "firstname",
                                      "first_name",
                                    ]);
                                    const lastName = hubSpotText(properties, [
                                      "lastname",
                                      "last_name",
                                    ]);
                                    const fullName =
                                      hubSpotText(properties, [
                                        "name",
                                        "full_name",
                                      ]) ||
                                      [firstName, lastName]
                                        .filter(Boolean)
                                        .join(" ") ||
                                      hubSpotText(row, ["name", "label"]) ||
                                      `Contact ${recordId || index + 1}`;
                                    const email = hubSpotText(properties, [
                                      "email",
                                      "hs_email",
                                    ]);
                                    const phone = hubSpotText(properties, [
                                      "phone",
                                      "mobilephone",
                                      "mobile_phone",
                                    ]);
                                    const company = hubSpotText(properties, [
                                      "company",
                                      "associatedcompany",
                                    ]);
                                    const jobTitle = hubSpotText(properties, [
                                      "jobtitle",
                                      "job_title",
                                    ]);
                                    const lifecycle = hubSpotText(properties, [
                                      "lifecyclestage",
                                      "lifecyclestage_label",
                                    ]);
                                    const created = hubSpotDisplayDate(
                                      hubSpotText(row, [
                                        "createdAt",
                                        "created_at",
                                      ]) ||
                                        hubSpotText(properties, [
                                          "createdate",
                                          "created_at",
                                        ]),
                                    );
                                    return (
                                      <article
                                        key={recordId || email || index}
                                        className="rounded-xl border border-border bg-card p-3"
                                      >
                                        <div className="flex items-start justify-between gap-3">
                                          <div className="min-w-0">
                                            <p className="text-sm font-semibold leading-5">
                                              {fullName}
                                            </p>
                                            {email && (
                                              <p className="mt-1 break-all text-xs text-primary">
                                                {email}
                                              </p>
                                            )}
                                          </div>
                                          {lifecycle && (
                                            <span className="shrink-0 rounded-full bg-muted px-2 py-1 text-[10px] capitalize">
                                              {lifecycle.replace(/_/g, " ")}
                                            </span>
                                          )}
                                        </div>
                                        <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                                          {company && <p>Company: {company}</p>}
                                          {jobTitle && <p>Role: {jobTitle}</p>}
                                          {phone && <p>Phone: {phone}</p>}
                                          {recordId && (
                                            <p>Contact ID: {recordId}</p>
                                          )}
                                        </div>
                                        {created && (
                                          <p className="mt-2 text-[10px] text-muted-foreground">
                                            Created {created}
                                          </p>
                                        )}
                                      </article>
                                    );
                                  })}
                                  {rows.length > 10 && (
                                    <p className="text-[11px] text-muted-foreground">
                                      Showing 10 of {rows.length} results.
                                    </p>
                                  )}
                                </div>
                              ) : (
                                <div className="rounded-lg border border-dashed border-border px-3 py-4 text-center">
                                  <p className="text-sm font-medium">
                                    No{" "}
                                    {isHubSpotTicketSearch
                                      ? "tickets"
                                      : "contacts"}{" "}
                                    found
                                  </p>
                                  <p className="mt-1 text-xs text-muted-foreground">
                                    Try a different search value or search
                                    criterion.
                                  </p>
                                </div>
                              );
                            }
                            return rows.length ? (
                              <div className="space-y-2">
                                {rows.slice(0, 10).map((row, index) => {
                                  const isGmailFetch =
                                    message.tool_selection?.action_name ===
                                    "GMAIL_FETCH_EMAILS";
                                  const isSlackFetch =
                                    String(
                                      message.tool_selection?.action_name || "",
                                    ).toUpperCase() ===
                                    "SLACK_FETCH_CONVERSATION_HISTORY";
                                  const slackText = isSlackFetch
                                    ? slackMessageText(row)
                                    : "";
                                  const title = String(
                                    row.subject ||
                                      row.name ||
                                      row.channel_name ||
                                      row.email ||
                                      row.text ||
                                      row.title ||
                                      (isSlackFetch
                                        ? `Message ${index + 1}`
                                        : `Result ${index + 1}`),
                                  );
                                  const sender = String(
                                    row.from ||
                                      row.sender ||
                                      row.user_name ||
                                      row.username ||
                                      row.email ||
                                      row.sender_email ||
                                      "",
                                  );
                                  const detail = isGmailFetch
                                    ? emailSummary(row)
                                    : isSlackFetch
                                      ? slackMessageSummary(row)
                                      : emailBodyText(
                                          row.summary ||
                                            row.ai_summary ||
                                            row.snippet ||
                                            row.preview ||
                                            row.body_preview ||
                                            row.purpose ||
                                            row.topic ||
                                            row.content ||
                                            row.text ||
                                            "",
                                        );
                                  const emailId = String(
                                    row.message_id ||
                                      row.id ||
                                      row.thread_id ||
                                      row.messageId ||
                                      row.threadId ||
                                      "",
                                  );
                                  const subjectQuery = [
                                    title ? `subject:(${title})` : "",
                                    sender ? `from:(${sender})` : "",
                                  ]
                                    .filter(Boolean)
                                    .join(" ");
                                  const emailUrl = String(
                                    row.web_url ||
                                      row.html_url ||
                                      row.message_url ||
                                      row.gmail_url ||
                                      row.permalink ||
                                      (isGmailFetch && emailId
                                        ? `https://mail.google.com/mail/u/0/#all/${encodeURIComponent(emailId)}`
                                        : isGmailFetch && subjectQuery
                                          ? `https://mail.google.com/mail/u/0/#search/${encodeURIComponent(subjectQuery)}`
                                          : ""),
                                  );
                                  const date = String(
                                    row.date ||
                                      row.timestamp ||
                                      row.created_at ||
                                      row.ts ||
                                      "",
                                  );
                                  return (
                                    <article
                                      key={String(
                                        row.id || row.message_id || index,
                                      )}
                                      className={
                                        isGmailFetch || isSlackFetch
                                          ? "rounded-xl border border-border/80 bg-card px-3.5 py-3 transition-colors hover:border-primary/30"
                                          : "rounded-lg border border-border bg-muted/30 p-2.5"
                                      }
                                    >
                                      <div className="flex items-start gap-3">
                                        <div className="min-w-0 flex-1">
                                          <p className="truncate text-sm font-semibold leading-5">
                                            {title}
                                          </p>
                                          {sender && (
                                            <p className="mt-1 truncate text-[11px] text-muted-foreground">
                                              {sender}
                                            </p>
                                          )}
                                          {date && (
                                            <p className="mt-1 text-[10px] text-muted-foreground/80">
                                              {date}
                                            </p>
                                          )}
                                        </div>
                                        {(isGmailFetch || isSlackFetch) && (
                                          <Button
                                            type="button"
                                            variant="ghost"
                                            size="icon"
                                            className="h-8 w-8 shrink-0 rounded-full text-muted-foreground hover:text-primary"
                                            aria-label={`View ${isSlackFetch ? "message" : "email"} details: ${title}`}
                                            title={
                                              isSlackFetch
                                                ? "View message details"
                                                : "View email summary"
                                            }
                                            onClick={() =>
                                              setSelectedEmail({
                                                subject: title,
                                                sender,
                                                date,
                                                summary: isSlackFetch
                                                  ? slackText ||
                                                    "No readable message content was returned."
                                                  : detail ||
                                                    "No readable email content was returned.",
                                                url: isSlackFetch
                                                  ? ""
                                                  : emailUrl,
                                                kind: isSlackFetch
                                                  ? "slack"
                                                  : "email",
                                              })
                                            }
                                          >
                                            <Eye className="h-4 w-4" />
                                          </Button>
                                        )}
                                      </div>
                                      {isSlackFetch && (
                                        <p className="mt-2 line-clamp-2 text-xs leading-5 text-muted-foreground">
                                          {detail}
                                        </p>
                                      )}
                                      {!isGmailFetch &&
                                        !isSlackFetch &&
                                        detail && (
                                          <p className="mt-2 line-clamp-3 text-xs leading-5 text-muted-foreground">
                                            {detail}
                                          </p>
                                        )}
                                      {!isGmailFetch &&
                                        emailUrl.startsWith("https://") && (
                                          <a
                                            href={emailUrl}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-primary hover:underline"
                                          >
                                            <ExternalLink className="h-3.5 w-3.5" />{" "}
                                            Open
                                          </a>
                                        )}
                                    </article>
                                  );
                                })}
                              </div>
                            ) : (
                              <p className="text-xs text-muted-foreground">
                                The provider operation completed successfully.
                              </p>
                            );
                          })()}
                        </TicketToolCard>
                      </div>
                    )}
                    {message.tool_selection?.structured_action_error && (
                      <div className="mt-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs text-destructive">
                        The provider action failed. Review the submitted details
                        and correct the inputs before retrying.
                      </div>
                    )}
                    {message.role === "assistant" && message.tool_retry && (
                      <div className="mt-3">
                        <p className="text-xs text-muted-foreground">
                          The selected tool operation failed. Please try again.
                        </p>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          className="mt-2"
                          disabled={retryingExecutionId !== null}
                          onClick={() =>
                            retryFailedToolOperation(
                              message.tool_retry!.execution_id,
                            )
                          }
                        >
                          {retryingExecutionId ===
                          message.tool_retry.execution_id ? (
                            <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <RefreshCw className="mr-2 h-3.5 w-3.5" />
                          )}
                          Retry operation
                        </Button>
                      </div>
                    )}
                    {message.attachments && message.attachments.length > 0 && (
                      <div className="mt-3 space-y-2">
                        {message.attachments.map((attachment) => {
                          const busy =
                            attachment.localStatus === "processing" ||
                            attachment.ingestion_status === "pending" ||
                            attachment.ingestion_status === "processing";
                          const failed =
                            attachment.localStatus === "failed" ||
                            attachment.ingestion_status === "failed";
                          const sizeLabel =
                            attachment.size_bytes < 1024 * 1024
                              ? `${Math.max(1, Math.round(attachment.size_bytes / 1024))} KB`
                              : `${(attachment.size_bytes / (1024 * 1024)).toFixed(1)} MB`;
                          return (
                            <div
                              key={attachment.id}
                              className="flex min-w-0 max-w-[min(100%,380px)] items-center gap-3 rounded-xl border border-border/80 bg-background/80 px-3 py-2.5 text-foreground shadow-sm"
                            >
                              <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                                {busy && (
                                  <Loader2
                                    className="absolute -inset-1 h-11 w-11 animate-spin text-primary/70"
                                    strokeWidth={1.5}
                                    aria-label="File processing"
                                  />
                                )}
                                <Paperclip className="relative h-4 w-4" />
                              </div>
                              <div className="min-w-0 flex-1">
                                <p
                                  className="truncate text-xs font-medium"
                                  title={attachment.original_filename}
                                >
                                  {attachment.original_filename}
                                </p>
                                <p className="text-[11px] text-muted-foreground">
                                  {sizeLabel}
                                </p>
                              </div>
                              {failed ? (
                                <span
                                  title="File processing failed"
                                  className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-destructive/10 text-destructive"
                                >
                                  <X className="h-3.5 w-3.5" />
                                </span>
                              ) : (
                                <Check
                                  className="h-4 w-4 shrink-0 text-emerald-600"
                                  aria-label="File ready"
                                />
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {relatedPendingActions.map((action) => (
                      <div
                        key={action.id}
                        className="mt-3 rounded-xl border bg-background p-3 text-foreground shadow-sm"
                      >
                        <div className="flex items-center justify-between gap-3">
                          <p className="text-xs font-semibold">
                            Approval required
                          </p>
                          <span className="rounded-full bg-amber-500/10 px-2 py-1 text-[10px] font-medium text-amber-700 dark:text-amber-300">
                            Pending
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {friendlyActionLabel(action.tool_name)}
                        </p>
                        <div className="mt-3 rounded-lg border bg-muted/30 p-3">
                          <p className="mb-2 text-xs font-semibold">
                            Review exactly what will be sent or changed
                          </p>
                          {editingPendingActionId === action.id ? (
                            <div className="space-y-3">
                              {approvalEntries(action.arguments || {}).map(
                                ([key, value]) => (
                                  <div key={key} className="min-w-0">
                                    <label className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                                      {approvalFieldLabel(key)}
                                    </label>
                                    <Textarea
                                      value={editedPendingArguments[key] ?? ""}
                                      onChange={(event) =>
                                        setEditedPendingArguments(
                                          (current) => ({
                                            ...current,
                                            [key]: event.target.value,
                                          }),
                                        )
                                      }
                                      rows={
                                        [
                                          "body",
                                          "text",
                                          "message",
                                          "content",
                                          "hs_note_body",
                                        ].includes(key)
                                          ? 6
                                          : 2
                                      }
                                      className="mt-1 min-h-0 resize-y bg-background text-sm"
                                    />
                                  </div>
                                ),
                              )}
                              <div className="flex justify-end gap-2">
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={actionBusy === action.id}
                                  onClick={() => {
                                    setEditingPendingActionId(null);
                                    setEditedPendingArguments({});
                                  }}
                                >
                                  Cancel
                                </Button>
                                <Button
                                  size="sm"
                                  disabled={actionBusy === action.id}
                                  onClick={async () => {
                                    setActionBusy(action.id);
                                    try {
                                      const nextArguments: Record<
                                        string,
                                        unknown
                                      > = {
                                        ...(action.arguments || {}),
                                      };
                                      for (const [
                                        key,
                                        rawValue,
                                      ] of Object.entries(
                                        editedPendingArguments,
                                      )) {
                                        const original =
                                          action.arguments?.[key];
                                        if (
                                          Array.isArray(original) ||
                                          (original !== null &&
                                            typeof original === "object")
                                        ) {
                                          nextArguments[key] =
                                            JSON.parse(rawValue);
                                        } else if (
                                          typeof original === "number"
                                        ) {
                                          const parsed = Number(rawValue);
                                          if (!Number.isFinite(parsed)) {
                                            throw new Error(
                                              `${approvalFieldLabel(key)} must be a valid number.`,
                                            );
                                          }
                                          nextArguments[key] = parsed;
                                        } else if (
                                          typeof original === "boolean"
                                        ) {
                                          if (
                                            !["true", "false"].includes(
                                              rawValue.trim().toLowerCase(),
                                            )
                                          ) {
                                            throw new Error(
                                              `${approvalFieldLabel(key)} must be true or false.`,
                                            );
                                          }
                                          nextArguments[key] =
                                            rawValue.trim().toLowerCase() ===
                                            "true";
                                        } else if (
                                          original === null &&
                                          rawValue.trim() === "null"
                                        ) {
                                          nextArguments[key] = null;
                                        } else {
                                          nextArguments[key] = rawValue;
                                        }
                                      }
                                      const updated =
                                        await pendingActionsApi.revise(
                                          action.id,
                                          action.arguments_sha256,
                                          nextArguments,
                                        );
                                      setPendingActions((items) =>
                                        items.map((item) =>
                                          item.id === action.id
                                            ? updated
                                            : item,
                                        ),
                                      );
                                      setEditingPendingActionId(null);
                                      setEditedPendingArguments({});
                                      toast.success(
                                        "Changes saved. Review the updated approval before approving.",
                                      );
                                    } catch (error) {
                                      toast.error(
                                        error instanceof Error
                                          ? error.message
                                          : "Unable to save changes.",
                                      );
                                    } finally {
                                      setActionBusy(null);
                                    }
                                  }}
                                >
                                  {actionBusy === action.id ? (
                                    <Loader2 className="mr-1 h-3.5 w-3.5 animate-spin" />
                                  ) : null}
                                  Save changes
                                </Button>
                              </div>
                            </div>
                          ) : (
                            <dl className="space-y-3">
                              {approvalEntries(action.arguments || {}).map(
                                ([key, value]) => (
                                  <div key={key} className="min-w-0">
                                    <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                                      {approvalFieldLabel(key)}
                                    </dt>
                                    <dd className="mt-1 whitespace-pre-wrap break-words text-sm leading-5">
                                      {approvalValue(value)}
                                    </dd>
                                  </div>
                                ),
                              )}
                            </dl>
                          )}
                          {Object.keys(action.arguments || {}).length === 0 && (
                            <p className="text-sm text-destructive">
                              No action details were generated. Do not approve
                              this request.
                            </p>
                          )}
                        </div>
                        {approvalPreviewIssue(action) && (
                          <p className="mt-2 rounded-md border border-destructive/30 bg-destructive/5 p-2 text-xs text-destructive">
                            Cannot approve: {approvalPreviewIssue(action)}
                          </p>
                        )}
                        <p className="mt-2 text-xs text-muted-foreground">
                          Approval executes this exact payload. Save edits or
                          retry with AI to update it before approval.
                        </p>
                        {aiRevisionActionId === action.id && (
                          <div className="mt-3 space-y-2 rounded-lg border bg-muted/20 p-3">
                            <Textarea
                              value={aiRevisionInstruction}
                              onChange={(event) =>
                                setAiRevisionInstruction(event.target.value)
                              }
                              placeholder="Describe how the assistant should revise this action…"
                              rows={3}
                              maxLength={5000}
                              disabled={revisionAiBusyId === action.id}
                            />
                            <div className="flex justify-end gap-2">
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={revisionAiBusyId === action.id}
                                onClick={() => {
                                  setAiRevisionActionId(null);
                                  setAiRevisionInstruction("");
                                }}
                              >
                                Cancel
                              </Button>
                              <Button
                                size="sm"
                                disabled={
                                  !aiRevisionInstruction.trim() ||
                                  revisionAiBusyId === action.id
                                }
                                onClick={() => retryPendingActionWithAI(action)}
                              >
                                {revisionAiBusyId === action.id ? (
                                  <Loader2 className="mr-1 h-3.5 w-3.5 animate-spin" />
                                ) : (
                                  <Sparkles className="mr-1 h-3.5 w-3.5" />
                                )}
                                Generate revision
                              </Button>
                            </div>
                          </div>
                        )}
                        <div className="mt-3 flex flex-wrap justify-end gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={
                              actionBusy === action.id ||
                              revisionAiBusyId === action.id
                            }
                            onClick={() => {
                              setSelectedToolId("");
                              setSelectedActionName("");
                              setEmailTo("");
                              setEmailCc("");
                              setEmailBcc("");
                              setRevisionPendingActionId(null);
                              setAiRevisionActionId(null);
                              setEditingPendingActionId(action.id);
                              setEditedPendingArguments(
                                Object.fromEntries(
                                  Object.entries(action.arguments || {}).map(
                                    ([key, value]) => [
                                      key,
                                      typeof value === "string"
                                        ? value
                                        : (JSON.stringify(value, null, 2) ??
                                          ""),
                                    ],
                                  ),
                                ),
                              );
                            }}
                          >
                            <Pencil className="mr-1 h-3.5 w-3.5" />
                            Edit
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={
                              actionBusy === action.id ||
                              revisionAiBusyId === action.id
                            }
                            onClick={() => {
                              setSelectedToolId("");
                              setSelectedActionName("");
                              setEmailTo("");
                              setEmailCc("");
                              setEmailBcc("");
                              setRevisionPendingActionId(null);
                              setEditingPendingActionId(null);
                              setAiRevisionActionId((current) =>
                                current === action.id ? null : action.id,
                              );
                              setAiRevisionInstruction("");
                            }}
                          >
                            <Sparkles className="mr-1 h-3.5 w-3.5" />
                            Retry with AI
                          </Button>
                          <Button
                            size="sm"
                            disabled={
                              actionBusy === action.id ||
                              revisionAiBusyId === action.id ||
                              editingPendingActionId === action.id ||
                              aiRevisionActionId === action.id ||
                              Boolean(approvalPreviewIssue(action))
                            }
                            onClick={async () => {
                              setActionBusy(action.id);
                              try {
                                const result = await pendingActionsApi.approve(
                                  action.id,
                                  action.arguments_sha256,
                                );
                                setPendingActions((items) =>
                                  items.map((item) =>
                                    item.id === action.id
                                      ? result.action
                                      : item,
                                  ),
                                );
                                const outcomeMessage: DisplayMessage = {
                                  id:
                                    result.assistant_message?.id ??
                                    `pending-action-${action.id}-result`,
                                  role: "assistant",
                                  content: result.message,
                                  citations: [],
                                  created_at:
                                    result.assistant_message?.created_at ??
                                    new Date().toISOString(),
                                };
                                setMessages((items) =>
                                  items.some(
                                    (item) => item.id === outcomeMessage.id,
                                  )
                                    ? items.map((item) =>
                                        item.id === outcomeMessage.id
                                          ? outcomeMessage
                                          : item,
                                      )
                                    : [...items, outcomeMessage],
                                );
                                if (result.action.status === "executed") {
                                  toast.success(result.message);
                                } else {
                                  toast.error(result.message);
                                }
                              } catch (error) {
                                toast.error(
                                  error instanceof Error
                                    ? error.message
                                    : "Action approval failed.",
                                );
                              } finally {
                                setActionBusy(null);
                              }
                            }}
                          >
                            {actionBusy === action.id ? (
                              <Loader2 className="mr-1 h-3.5 w-3.5 animate-spin" />
                            ) : null}
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={
                              actionBusy === action.id ||
                              revisionAiBusyId === action.id ||
                              editingPendingActionId === action.id ||
                              aiRevisionActionId === action.id
                            }
                            onClick={async () => {
                              setActionBusy(action.id);
                              try {
                                const result = await pendingActionsApi.deny(
                                  action.id,
                                );
                                setPendingActions((items) =>
                                  items.map((item) =>
                                    item.id === action.id
                                      ? result.action
                                      : item,
                                  ),
                                );
                                const outcomeMessage: DisplayMessage = {
                                  id:
                                    result.assistant_message?.id ??
                                    `pending-action-${action.id}-result`,
                                  role: "assistant",
                                  content: result.message,
                                  citations: [],
                                  created_at:
                                    result.assistant_message?.created_at ??
                                    new Date().toISOString(),
                                };
                                setMessages((items) =>
                                  items.some(
                                    (item) => item.id === outcomeMessage.id,
                                  )
                                    ? items.map((item) =>
                                        item.id === outcomeMessage.id
                                          ? outcomeMessage
                                          : item,
                                      )
                                    : [...items, outcomeMessage],
                                );
                                toast.success(result.message);
                              } catch (error) {
                                toast.error(
                                  error instanceof Error
                                    ? error.message
                                    : "Action cancellation failed.",
                                );
                              } finally {
                                setActionBusy(null);
                              }
                            }}
                          >
                            Deny
                          </Button>
                        </div>
                      </div>
                    ))}

                    {message.localStatus === "failed" && (
                      <p className="mt-1 text-xs text-red-300">
                        Not sent — edit the message and try again.
                      </p>
                    )}

                    {message.role !== "user" &&
                      message.citations?.some((citation) => citation.url) && (
                        <button
                          type="button"
                          onClick={() => setCitationDrawerMessage(message)}
                          className="mt-3 inline-flex items-center gap-1.5 border-t border-border/70 pt-2 text-xs font-medium text-primary hover:underline"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          Sources (
                          {
                            message.citations.filter((citation) => citation.url)
                              .length
                          }
                          )
                        </button>
                      )}
                  </div>
                </div>
              );
            });
          })()}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Reviewing ticket context…
            </div>
          )}
        </div>

        <form
          onSubmit={sendMessage}
          className="shrink-0 border-t border-border/80 bg-background/95 p-3 backdrop-blur sm:p-4"
        >
          {selectedFiles.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-2 rounded-xl border border-border/80 bg-card/70 p-2.5">
              {selectedFiles.map((file, index) => (
                <span
                  key={`${file.name}-${index}`}
                  className="inline-flex max-w-full items-center gap-2 rounded-xl border border-border/80 bg-background px-3 py-2 text-xs shadow-sm"
                >
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Paperclip className="h-3.5 w-3.5" />
                  </span>
                  <span className="min-w-0">
                    <span className="block max-w-[220px] truncate font-medium">
                      {file.name}
                    </span>
                    <span className="text-[10px] text-muted-foreground">
                      {file.size < 1024 * 1024
                        ? `${Math.max(1, Math.round(file.size / 1024))} KB`
                        : `${(file.size / (1024 * 1024)).toFixed(1)} MB`}
                    </span>
                  </span>

                  <button
                    type="button"
                    className="ml-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
                    aria-label={`Remove ${file.name}`}
                    onClick={() =>
                      setSelectedFiles((current) =>
                        current.filter((_, i) => i !== index),
                      )
                    }
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          )}

          {toolPickerOpen ? (
            <div className="mb-3 flex w-full items-center gap-2 rounded-xl border border-border/80 bg-card/80 p-2">
              <div className="flex min-w-0 flex-1 flex-col gap-2 sm:flex-row">
                <Select
                  value={selectedToolId}
                  onValueChange={(value) => {
                    setRevisionPendingActionId(null);
                    setSelectedToolId(value);
                  }}
                  disabled={
                    sending ||
                    selectedFiles.length > 0 ||
                    connectedTools.length === 0
                  }
                >
                  <SelectTrigger
                    aria-label="Select connected tool"
                    className="h-10 w-full rounded-xl border-border/80 bg-background text-sm shadow-none sm:w-[210px]"
                  >
                    <SelectValue
                      placeholder={
                        connectedTools.length === 0
                          ? "No connected tools"
                          : "Select a tool"
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {connectedTools.map((tool) => (
                      <SelectItem key={tool.id} value={tool.id}>
                        {connectorToolLabel(tool)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>

                <Select
                  value={selectedActionName}
                  onValueChange={(value) => {
                    setRevisionPendingActionId(null);
                    setSelectedActionName(value);
                  }}
                  disabled={
                    !selectedToolId ||
                    sending ||
                    selectedFiles.length > 0 ||
                    visibleActions.length === 0
                  }
                >
                  <SelectTrigger
                    aria-label="Select tool action"
                    className="h-10 min-w-0 w-full flex-1 rounded-xl border-border/80 bg-background text-sm shadow-none"
                  >
                    <SelectValue
                      placeholder={
                        !selectedToolId
                          ? "Select a tool first"
                          : visibleActions.length === 0
                            ? "No actions available"
                            : "Select an action"
                      }
                    >
                      {selectedAction?.label || selectedAction?.name}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {visibleActions.map((action) => (
                      <SelectItem
                        key={action.name}
                        value={action.name}
                        textValue={action.label || action.name}
                      >
                        <div className="flex min-w-0 flex-col gap-0.5 py-0.5">
                          <span className="truncate font-medium">
                            {action.label || action.name}
                          </span>
                          <span className="line-clamp-2 max-w-[420px] text-xs text-muted-foreground">
                            {action.description}
                          </span>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <Button
                type="button"
                size="icon"
                variant="ghost"
                className="h-9 w-9 shrink-0 rounded-lg text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                aria-label="Close tool mode and return to typing"
                title="Back to typing"
                onClick={resetToolMode}
                disabled={sending || Boolean(actionBusy)}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          ) : null}

          {selectedAction &&
            selectedToolId &&
            [
              "GMAIL_SEND_EMAIL",
              "GMAIL_FETCH_EMAILS",
              "GMAIL_SEND_DRAFT",
              "SLACK_LIST_CONVERSATIONS",
              "SLACK_CHAT_POST_MESSAGE",
              "SLACK_FETCH_CONVERSATION_HISTORY",
              "HUBSPOT_SEARCH_TICKETS",
              "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA",
              "HUBSPOT_CREATE_TICKET",
              "HUBSPOT_UPDATE_TICKET",
              "HUBSPOT_CREATE_NOTE",
            ].includes(selectedActionName.toUpperCase()) && (
              <div className="max-h-[min(48vh,460px)] min-h-0 overflow-y-auto overscroll-contain pr-1">
                <TicketChatActionForm
                  ticketId={ticketId}
                  connectionId={selectedToolId}
                  actionName={selectedActionName}
                  contactEmail={contactEmail}
                  conversationId={activeConversationId}
                  onCompleted={async (_result, conversationId, executionId) => {
                    // The worker commits the assistant result before the execution
                    // status becomes completed. Fetch the exact conversation
                    // returned by the enqueue endpoint, not a possibly stale
                    // activeConversationId captured when the form mounted.
                    setActiveConversationId(conversationId);
                    let latest = await ticketsApi.conversation(
                      ticketId,
                      conversationId,
                    );
                    for (let attempt = 0; attempt < 4; attempt++) {
                      const hasLatestAction = (latest.messages || []).some(
                        (message) =>
                          message.tool_selection?.execution_id ===
                            executionId &&
                          (message.tool_selection?.structured_action_result ||
                            message.tool_selection?.structured_action_error),
                      );
                      if (hasLatestAction) break;
                      await new Promise((resolve) =>
                        window.setTimeout(resolve, 300),
                      );
                      latest = await ticketsApi.conversation(
                        ticketId,
                        conversationId,
                      );
                    }
                    setMessages(latest.messages || []);
                    const history = await ticketsApi.conversations(ticketId);
                    setConversations(normalizeConversations(history));
                    resetToolMode();
                  }}
                />
              </div>
            )}

          {(!selectedAction ||
            !selectedToolId ||
            ![
              "GMAIL_SEND_EMAIL",
              "GMAIL_FETCH_EMAILS",
              "GMAIL_SEND_DRAFT",
              "SLACK_LIST_CONVERSATIONS",
              "SLACK_CHAT_POST_MESSAGE",
              "SLACK_FETCH_CONVERSATION_HISTORY",
              "HUBSPOT_SEARCH_TICKETS",
              "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA",
              "HUBSPOT_CREATE_TICKET",
              "HUBSPOT_UPDATE_TICKET",
              "HUBSPOT_CREATE_NOTE",
            ].includes(selectedActionName.toUpperCase())) && (
            <div className="flex min-w-0 items-end gap-2 rounded-2xl border border-border/80 bg-card px-3 py-2 shadow-sm transition-colors focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-primary/10">
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.csv,.xlsx,.xls,.png,.jpg,.jpeg,.webp"
                className="hidden"
                onChange={handleFileSelection}
              />
              <Button
                type="button"
                size="icon"
                variant="ghost"
                className="mb-0.5 h-8 w-8 shrink-0 rounded-lg text-muted-foreground"
                disabled={sending}
                onClick={handleAttachClick}
                aria-label="Attach files"
              >
                <Paperclip className="h-4 w-4" />
              </Button>
              <Textarea
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                placeholder="Ask about this ticket…"
                rows={1}
                maxLength={10000}
                disabled={sending}
                className="max-h-36 min-h-9 flex-1 resize-none border-0 bg-transparent px-1 py-2 text-sm shadow-none focus-visible:ring-0 focus-visible:ring-offset-0"
              />
              {!toolPickerOpen && (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  className="mb-0.5 h-8 shrink-0 rounded-lg px-2.5 text-xs"
                  disabled={sending || connectedTools.length === 0}
                  onClick={() => setToolPickerOpen(true)}
                >
                  <Sparkles className="mr-1.5 h-3.5 w-3.5" /> Use a tool
                </Button>
              )}
              <Button
                type="submit"
                size="icon"
                className="mb-0.5 h-8 w-8 shrink-0 rounded-lg"
                disabled={
                  (!draft.trim() && selectedFiles.length === 0) || sending
                }
                aria-label="Send message"
              >
                {sending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
              </Button>
            </div>
          )}

          {(!selectedAction ||
            !selectedToolId ||
            ![
              "GMAIL_SEND_EMAIL",
              "GMAIL_FETCH_EMAILS",
              "GMAIL_SEND_DRAFT",
              "SLACK_LIST_CONVERSATIONS",
              "SLACK_CHAT_POST_MESSAGE",
              "SLACK_FETCH_CONVERSATION_HISTORY",
              "HUBSPOT_SEARCH_TICKETS",
              "HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA",
              "HUBSPOT_CREATE_TICKET",
              "HUBSPOT_UPDATE_TICKET",
              "HUBSPOT_CREATE_NOTE",
            ].includes(selectedActionName.toUpperCase())) && (
            <p className="mt-1.5 px-2 text-[10px] text-muted-foreground">
              Ticket-scoped conversation · recommendations require agent review
            </p>
          )}

          {/* {toolPickerOpen && (
            <div className="mt-2 flex justify-end">
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={resetToolMode}
                disabled={sending || Boolean(actionBusy)}
              >
                <X className="mr-1.5 h-3.5 w-3.5" /> Close tool mode
              </Button>
            </div>
          )} */}
        </form>

        {messageContextMenu && (
          <div
            role="menu"
            aria-label="Message actions"
            className="fixed z-[100] min-w-40 rounded-md border bg-popover p-1 text-popover-foreground shadow-md"
            style={{ left: messageContextMenu.x, top: messageContextMenu.y }}
            onClick={handleMessageMenuClick}
          >
            <button
              type="button"
              role="menuitem"
              onClick={handleCopyMessage}
              className="flex w-full items-center gap-2 rounded-sm px-3 py-2 text-left text-sm hover:bg-accent"
            >
              <Copy className="h-4 w-4" />
              Copy message
            </button>
          </div>
        )}
      </div>

      {confirmation && (
        <div
          className="fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4"
          onMouseDown={handleConfirmationBackdropMouseDown}
        >
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="ticket-chat-confirm-title"
            aria-describedby="ticket-chat-confirm-description"
            className="w-full max-w-md rounded-xl border bg-card p-5 shadow-xl"
          >
            <h3
              id="ticket-chat-confirm-title"
              className="text-base font-semibold"
            >
              {confirmation.type === "delete"
                ? "Delete conversation?"
                : "Clear conversation messages?"}
            </h3>

            <p
              id="ticket-chat-confirm-description"
              className="mt-2 text-sm leading-6 text-muted-foreground"
            >
              {confirmation.type === "delete"
                ? "Are you sure you want to delete this conversation? This action cannot be undone."
                : "Are you sure you want to clear all messages in this conversation? The conversation itself will remain."}
            </p>

            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={confirming}
                onClick={handleCloseConfirmation}
              >
                Cancel
              </Button>

              <Button
                variant="destructive"
                disabled={confirming}
                onClick={handleRunConfirmation}
              >
                {confirming && (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                )}

                {confirmation.type === "delete"
                  ? "Delete conversation"
                  : "Clear messages"}
              </Button>
            </div>
          </div>
        </div>
      )}
      <Dialog
        open={selectedEmail !== null}
        onOpenChange={(open) => {
          if (!open) setSelectedEmail(null);
        }}
      >
        <DialogContent className="max-h-[85vh] max-w-[calc(100vw-2rem)] overflow-x-hidden overflow-y-auto [overflow-wrap:anywhere] sm:max-w-xl">
          <DialogHeader>
            <DialogTitle className="pr-6 text-base leading-6">
              {selectedEmail?.subject ||
                (selectedEmail?.kind === "slack"
                  ? "Slack message"
                  : "Email summary")}
            </DialogTitle>
            <DialogDescription>
              {selectedEmail?.sender}
              {selectedEmail?.date ? ` · ${selectedEmail.date}` : ""}
            </DialogDescription>
          </DialogHeader>
          <div className="w-full min-w-0 overflow-x-hidden rounded-xl border bg-muted/30 p-4">
            <p className="whitespace-pre-wrap break-all text-sm leading-6 text-foreground">
              {selectedEmail?.summary}
            </p>
          </div>
          {selectedEmail?.url.startsWith("https://") && (
            <div className="flex justify-end">
              <Button asChild>
                <a
                  href={selectedEmail.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <ExternalLink className="mr-2 h-4 w-4" />
                  Open email in Gmail
                </a>
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
      <Sheet
        open={citationDrawerMessage !== null}
        onOpenChange={handleCitationDrawerOpenChange}
      >
        <SheetContent
          side="left"
          className="w-full overflow-y-auto sm:max-w-lg"
        >
          <SheetHeader>
            <SheetTitle>Sources & citations</SheetTitle>
            <SheetDescription>
              External sources used to support this response.
            </SheetDescription>
          </SheetHeader>
          <div className="space-y-3 px-4 pb-4">
            {(citationDrawerMessage?.citations || [])
              .filter((citation) => citation.url)
              .map((citation, index) => (
                <article
                  key={`${citation.url}-${index}`}
                  className="rounded-lg border bg-background p-3"
                >
                  <a
                    href={citation.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
                  >
                    {citation.title || citation.source || "Open source"}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {citation.source || citation.url}
                  </p>
                  {citation.excerpt && (
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-muted-foreground">
                      {citation.excerpt}
                    </p>
                  )}
                </article>
              ))}
          </div>
        </SheetContent>
      </Sheet>
    </section>
  );
}
