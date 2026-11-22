import type { ConnectorConnection } from "@/lib/api/services/connectors";
import type { PendingAction } from "@/lib/api/services/pending-actions";
import type {
  TicketConversationMessage,
  TicketConversationSummary,
} from "@/lib/api/services/tickets";

/**
 * Pure formatting and provider-payload helpers used by the ticket chat.
 * Kept outside the view component so UI changes do not mix with data shaping.
 */
export function connectorToolLabel(connection: ConnectorConnection): string {
  const provider = String(connection.provider || "").trim();

  if (provider) {
    const normalized = provider
      .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
      .replace(/[._-]+/g, " ")
      .trim();

    const knownNames: Record<string, string> = {
      gmail: "Gmail",
      "google drive": "Google Drive",
      "google sheets": "Google Sheets",
      "google calendar": "Google Calendar",
      slack: "Slack",
      "microsoft teams": "Microsoft Teams",
      outlook: "Outlook",
      jira: "Jira",
      trello: "Trello",
      notion: "Notion",
      hubspot: "HubSpot",
      zendesk: "Zendesk",
    };

    return (
      knownNames[normalized.toLowerCase()] ??
      normalized.replace(/\b\w/g, (character) => character.toUpperCase())
    );
  }

  const displayName = String(connection.display_name || "").trim();
  if (displayName && !/^primary connection$/i.test(displayName)) {
    return displayName;
  }

  return "Connected tool";
}

export function approvalFieldLabel(value: string): string {
  return value
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function approvalValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "string") {
    if (!isMeaningfulApprovalValue(value)) return "Not generated";
    return value;
  }
  if (typeof value === "number" || typeof value === "boolean")
    return String(value);
  if (Array.isArray(value)) {
    return value.map((item) => approvalValue(item)).join("\n");
  }
  return JSON.stringify(value, null, 2) ?? String(value);
}

export function isMeaningfulApprovalValue(value: unknown): boolean {
  if (typeof value !== "string") return value !== undefined && value !== null;
  const text = value.trim();
  if (!text) return false;
  if (
    /^(?::|;|-|--|\.{3}|…|n\/a|none|null|subject:|body:|message:|\[subject\]|\[body\])$/i.test(
      text,
    )
  ) {
    return false;
  }
  return (
    !/^[\s:;,.!?…\-–—_]+$/.test(text) &&
    !/^(subject|body|message)\s*:\s*$/i.test(text)
  );
}

export function approvalPreviewIssue(action: PendingAction): string | null {
  const args = action.arguments || {};
  const value = (...keys: string[]) =>
    keys.map((key) => args[key]).find(isMeaningfulApprovalValue);
  const name = action.tool_name.toUpperCase();
  if (name === "GMAIL_SEND_EMAIL") {
    if (!value("recipient_email", "to")) return "Recipient is missing.";
    if (!value("subject")) return "Email subject is missing.";
    if (!value("body", "message")) return "Email body is missing.";
  } else if (name === "GMAIL_SEND_DRAFT") {
    if (!value("draft_id")) return "Draft ID is missing.";
    if (!value("subject") || !value("body", "message")) {
      return "The existing draft content is not included in this approval payload. Retrieve and preview the draft before it can be sent.";
    }
  } else if (
    name === "SLACK_CHAT_POST_MESSAGE" ||
    name === "SLACK_REPLY_TO_MESSAGE"
  ) {
    if (!value("channel", "channel_id")) return "Slack channel is missing.";
    if (!value("text", "message", "content"))
      return "Slack message content is missing.";
  } else if (name === "HUBSPOT_CREATE_NOTE") {
    if (!value("hs_note_body", "body", "content"))
      return "Internal note content is missing.";
  } else if (name === "HUBSPOT_CREATE_TICKET") {
    if (!value("properties")) return "Ticket properties are missing.";
  } else if (name === "HUBSPOT_UPDATE_TICKET") {
    if (!value("ticket_id", "hs_object_id", "object_id"))
      return "Ticket identifier is missing.";
    if (!value("properties")) return "Ticket update fields are missing.";
  }
  return null;
}

export function approvalEntries(arguments_: Record<string, unknown>) {
  const preferred = [
    "recipient_email",
    "to",
    "cc",
    "bcc",
    "subject",
    "body",
    "message",
    "text",
    "channel",
    "draft_id",
    "ticket_id",
    "properties",
    "hs_ticket_subject",
    "hs_ticket_priority",
    "hs_pipeline_stage",
    "content",
    "note",
  ];
  const keys = Object.keys(arguments_);
  const ordered = [
    ...preferred.filter((key) => keys.includes(key)),
    ...keys.filter((key) => !preferred.includes(key)),
  ];
  return ordered.map((key) => [key, arguments_[key]] as const);
}

export function normalizeConversations(
  response:
    | TicketConversationSummary[]
    | { items: TicketConversationSummary[]; total: number },
): TicketConversationSummary[] {
  return Array.isArray(response) ? response : response.items || [];
}

export function actionFieldLabel(key: string): string {
  return key
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function friendlyActionLabel(
  actionName: string,
  result = false,
): string {
  const labels: Record<string, { submitted: string; result: string }> = {
    GMAIL_FETCH_EMAILS: { submitted: "Fetch emails", result: "Fetched emails" },
    GMAIL_SEND_EMAIL: { submitted: "Send email", result: "Email sent" },
    GMAIL_SEND_DRAFT: { submitted: "Send draft", result: "Draft sent" },
    SLACK_LIST_CONVERSATIONS: {
      submitted: "List channels",
      result: "Channels",
    },
    SLACK_CHAT_POST_MESSAGE: {
      submitted: "Post message",
      result: "Message posted",
    },
    SLACK_FETCH_CONVERSATION_HISTORY: {
      submitted: "Read messages",
      result: "Channel messages",
    },
    HUBSPOT_SEARCH_TICKETS: {
      submitted: "Search tickets",
      result: "Ticket search results",
    },
    HUBSPOT_SEARCH_CONTACTS_BY_CRITERIA: {
      submitted: "Search contacts",
      result: "Contact search results",
    },
    HUBSPOT_CREATE_TICKET: {
      submitted: "Create ticket",
      result: "Ticket created",
    },
    HUBSPOT_UPDATE_TICKET: {
      submitted: "Update ticket",
      result: "Ticket updated",
    },
    HUBSPOT_CREATE_NOTE: {
      submitted: "Add internal note",
      result: "Internal note added",
    },
  };
  const label = labels[actionName];
  return label
    ? result
      ? label.result
      : label.submitted
    : actionFieldLabel(
        actionName.replace(/^(GMAIL|SLACK|HUBSPOT)_/, "").replaceAll("_", " "),
      );
}

export function actionProviderLabel(
  actionName: string,
): "Gmail" | "Slack" | "HubSpot" | "Tool" {
  const normalized = actionName.toUpperCase();
  if (normalized.startsWith("GMAIL_")) return "Gmail";
  if (normalized.startsWith("SLACK_")) return "Slack";
  if (normalized.startsWith("HUBSPOT_")) return "HubSpot";
  return "Tool";
}

export function actionResultStatus(
  actionName: string,
): "sent" | "posted" | "created" | "updated" | "added" | "read" {
  const action = actionName.toUpperCase();
  if (action.includes("SEND_EMAIL") || action.includes("SEND_DRAFT"))
    return "sent";
  if (action.includes("POST_MESSAGE")) return "posted";
  if (action.includes("UPDATE")) return "updated";
  if (action.includes("CREATE_NOTE")) return "added";
  if (action.includes("CREATE")) return "created";
  return "read";
}

/**
 * Associates pending approvals with the assistant message for the user turn
 * that initiated them. Legacy actions without an origin ID are attached once.
 */
export function buildApprovalActionsByMessageId(
  messages: TicketConversationMessage[],
  pendingActions: PendingAction[],
  conversationId: string | null,
): Map<string, PendingAction[]> {
  const actionsByMessageId = new Map<string, PendingAction[]>();
  const claimedOriginMessageIds = new Set<string>();
  const approvalInstructionPattern =
    /approval\s+(?:is\s+)?required|review\s+the\s+pending\s+action|this action needs your approval/i;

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
        action.ticket_conversation_id === conversationId &&
        action.ticket_origin_message_id === originMessageId,
    );

    if (matchingActions.length > 0) {
      actionsByMessageId.set(candidate.id, matchingActions);
    }
  });

  const legacyActions = pendingActions.filter(
    (action) =>
      action.ticket_conversation_id === conversationId &&
      !action.ticket_origin_message_id,
  );

  if (legacyActions.length > 0) {
    const firstApprovalMessage = messages.find(
      (candidate) =>
        candidate.role === "assistant" &&
        approvalInstructionPattern.test(candidate.content),
    );

    if (firstApprovalMessage) {
      actionsByMessageId.set(firstApprovalMessage.id, [
        ...(actionsByMessageId.get(firstApprovalMessage.id) || []),
        ...legacyActions,
      ]);
    }
  }

  return actionsByMessageId;
}
