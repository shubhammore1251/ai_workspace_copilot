import { apiDelete, apiGet, apiPatch, apiPost } from "../request";
import { API_URLS } from "../urls";
import type { PaginatedResult } from "../types";

export interface TicketDeliveryInfo {
  channel: "gmail_thread" | "webhook_callback" | "unconfigured";
  available: boolean;
  label: string;
  description: string;
  status: string;
  status_label: string;
  mode: string | null;
  attempted_at: string | null;
  delivered_at: string | null;
}

export interface ResolutionInsights {
  schema_version: string;
  issue: {
    summary: string;
    category: string;
    priority: string;
    signals: string[];
  };
  policy: { references: string[]; evidence_available: boolean };
  knowledge_sources: {
    source: string;
    reference: string | null;
    excerpt: string | null;
  }[];
  recommended_next_action: string;
  verification_requirements: string[];
  draft: {
    status: string;
    quality_passed: boolean | null;
    quality_issue_categories: string[];
    review_status: string;
    human_review_required: boolean;
  };
  analytics: {
    issue_category: string;
    policy_references: string[];
    resolution_outcome: string;
    evidence_count: number;
    evidence_coverage: string;
    processing_duration_ms: number;
  };
}

export interface BackendTicket {
  id: string;
  customer_email: string | null;
  subject: string;
  body: string;
  source: string;
  status: string;
  category: string | null;
  priority: string;
  triage: Record<string, unknown> | null;
  resolution: Record<string, unknown> | null;
  resolution_insights: ResolutionInsights | null;
  delivery: TicketDeliveryInfo;
  messages?: { from: "customer" | "agent"; text: string; at: string }[];
  duplicate_of: string | null;
  created_at: string;
  updated_at: string;
}

export interface HubSpotSyncResult {
  provider: "hubspot";
  connection_id: string;
  action: string;
  fetched: number;
  imported: number;
  skipped: number;
  failed: number;
  has_more: boolean;
  next_cursor: string | null;
  errors: { ticket_id?: string; stage?: string; message: string }[];
}

export interface TicketSummary {
  total: number;
  open: number;
  awaiting_review: number;
  escalated: number;
  inbox_badge: number;
  by_status: Record<string, number>;
}

export interface TicketListParams {
  limit?: number;
  offset?: number;
  status?: string;
  priority?: string;
  category?: string;
  source?: string;
  search?: string;
}

export interface TicketIntelligence {
  ticket_id: string;
  summary: string;
  facts: Record<string, unknown>;
  investigation: string | null;
  resolution_summary: string | null;
  policy_references: Array<Record<string, unknown>>;
  version: number;
  indexed: boolean;
  updated_at: string;
}

export interface TicketChatCitation {
  source_type?: string;
  source?: string;
  citation?: string;
  url?: string;
  title?: string;
  excerpt?: string;
  location?: string;
}

export interface TicketConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface TicketToolSelection {
  connection_id?: string;
  provider?: string;
  action_name: string;
  arguments?: Record<string, unknown>;
  structured_form?: boolean;
  structured_action_result?: boolean;
  structured_action_error?: boolean;
  execution_id?: string;
  result?: unknown;
}

export interface TicketConversationAttachment {
  id: string;
  original_filename: string;
  extension?: string;
  content_type: string;
  size_bytes: number;
  ingestion_status?: "pending" | "processing" | "completed" | "failed" | string;
  created_at?: string;
}

export interface TicketConversationMessage {
  id: string;
  role: "user" | "assistant" | string;
  content: string;
  citations: TicketChatCitation[];
  tool_selection?: TicketToolSelection | null;
  tool_retry?: { execution_id: string; label: string } | null;
  attachments?: TicketConversationAttachment[];
  created_at: string;
}

export interface TicketConversationDetail {
  id: string;
  ticket_id: string;
  title: string;
  usage?: {
    chat_messages_per_conversation?: {
      used: number;
      limit: number | null;
      remaining: number | null;
      unlimited: boolean;
      limit_reached: boolean;
    };
  };
  messages: TicketConversationMessage[];
}

export interface TicketChatResponse {
  execution_id: string;
  conversation_id: string;
  ticket_id: string;
  status: "queued" | "running" | "completed" | "failed";
  user_message: TicketConversationMessage;
}

export interface TicketChatExecutionStatus {
  id: string;
  status: "queued" | "running" | "completed" | "failed";
  error: string | null;
  result?: unknown;
  /** Transient AI-generated form fields returned by the Celery result backend. */
  draft_result?: {
    action?: string;
    subject?: string;
    body?: string;
    description?: string;
    message?: string;
  } | null;
  action_name?: string | null;
  conversation_id: string;
  pending_action?: {
    id: string;
    ticket_conversation_id?: string | null;
    ticket_origin_message_id?: string | null;
    provider: string;
    tool_name: string;
    operation_type: string;
    summary: string;
    arguments: Record<string, unknown>;
    arguments_sha256: string;
    status: string;
    requested_at: string;
    expires_at: string;
  } | null;
}

export interface TicketStructuredActionResponse {
  ticket_id: string;
  conversation_id: string;
  execution_id: string;
  provider: string;
  action_name: string;
  status: "queued" | "running";
}

export const ticketsApi = {
  summary: (): Promise<TicketSummary> =>
    apiGet<TicketSummary>(API_URLS.tickets.summary),

  syncHubSpot: (limit = 100, connectionId?: string, after?: string | null) =>
    apiPost<HubSpotSyncResult>(API_URLS.tickets.syncHubSpot, undefined, {
      params: {
        limit,
        ...(connectionId ? { connection_id: connectionId } : {}),
        ...(after ? { after } : {}),
      },
      timeout: 120_000,
    }),

  list: async (
    params: TicketListParams = {},
  ): Promise<PaginatedResult<BackendTicket>> => {
    // FastAPI returns { items, total }; normalize it for the existing inbox UI.
    const response = await apiGet<
      BackendTicket[] | { items: BackendTicket[]; total: number }
    >(API_URLS.tickets.list, { params: { ...params } });

    if (Array.isArray(response)) {
      return {
        data: response,
        pagination: {
          total: response.length,
          limit: params.limit ?? response.length,
          offset: params.offset ?? 0,
          has_more: false,
        },
      };
    }

    const items = Array.isArray(response?.items) ? response.items : [];
    const total = Number(response?.total ?? items.length);
    return {
      data: items,
      pagination: {
        total,
        limit: params.limit ?? items.length,
        offset: params.offset ?? 0,
        has_more: (params.offset ?? 0) + items.length < total,
      },
    };
  },

  detail: (ticketId: string, timeoutMs?: number): Promise<BackendTicket> =>
    apiGet<BackendTicket>(API_URLS.tickets.detail(ticketId), {
      ...(timeoutMs ? { timeout: timeoutMs } : {}),
    }),

  updateSubject: (ticketId: string, subject: string) =>
    apiPatch<BackendTicket>(API_URLS.tickets.detail(ticketId), { subject }),

  deleteTicket: (ticketId: string) =>
    apiDelete(API_URLS.tickets.detail(ticketId)),

  lookup: (reference: string) =>
    apiGet<{
      ticket: BackendTicket;
      intelligence: {
        summary: string;
        version: number;
        indexed: boolean;
      } | null;
    }>(API_URLS.tickets.lookup, { params: { reference } }),

  intelligence: (ticketId: string): Promise<TicketIntelligence> =>
    apiGet<TicketIntelligence>(API_URLS.tickets.intelligence(ticketId)),

  createConversation: (ticketId: string) =>
    apiPost<TicketConversationSummary & { ticket_id: string }>(
      `${API_URLS.tickets.detail(ticketId)}/conversations`,
    ),

  chat: (
    ticketId: string,
    message: string,
    conversationId?: string | null,
    attachmentFileIds: string[] = [],
    selectedConnectionId?: string | null,
    selectedActionName?: string | null,
    emailComposition?: {
      to: string[];
      cc: string[];
      bcc: string[];
      subject: string;
      body: string;
    } | null,
    revisionPendingActionId?: string | null,
    draftRequest?: {
      action:
        | "gmail_send_email"
        | "slack_post_message"
        | "hubspot_create_ticket"
        | "hubspot_internal_note";
      additional_instructions?: string;
    } | null,
  ) => {
    const normalizedConnectionId = selectedConnectionId?.trim() || null;
    const normalizedActionName = selectedActionName?.trim() || null;

    return apiPost<TicketChatResponse>(
      API_URLS.tickets.chat(ticketId),
      {
        message,
        conversation_id: conversationId ?? null,
        attachment_file_ids: attachmentFileIds,
        selected_connection_id: normalizedConnectionId,
        selected_action_name: normalizedActionName,
        email_composition: emailComposition ?? null,
        revision_pending_action_id: revisionPendingActionId ?? null,
        draft_request: draftRequest ?? null,
      },
      { timeout: 30000 },
    );
  },

  executeChatAction: (
    ticketId: string,
    payload: {
      connection_id: string;
      action_name: string;
      arguments: Record<string, unknown>;
      conversation_id?: string | null;
    },
  ) =>
    apiPost<TicketStructuredActionResponse>(
      API_URLS.tickets.chatAction(ticketId),
      payload,
      { timeout: 15000 },
    ),

  actionMetadata: (ticketId: string, connectionId: string) =>
    apiGet<{
      provider: string;
      channels?:
        | Array<{
            id?: string;
            name?: string;
            num_members?: number;
            member_count?: number;
            purpose?: string;
            topic?: string | { value?: string };
          }>
        | {
            channels?: Array<{
              id?: string;
              name?: string;
              num_members?: number;
              member_count?: number;
              purpose?: string;
              topic?: string | { value?: string };
            }>;
            data?: Array<{
              id?: string;
              name?: string;
              num_members?: number;
              member_count?: number;
              purpose?: string;
              topic?: string | { value?: string };
            }>;
          };
      drafts?: unknown;
      fields?: Record<
        string,
        { label: string; options: { label: string; value: string }[] }
      >;
      pipelines?: {
        value: string;
        label: string;
        stages: { value: string; label: string }[];
      }[];
      metadata_available?: boolean;
    }>(`${API_URLS.tickets.detail(ticketId)}/chat/action-metadata`, {
      params: { connection_id: connectionId },
    }),

  chatExecution: (
    ticketId: string,
    executionId: string,
  ): Promise<TicketChatExecutionStatus> =>
    apiGet<TicketChatExecutionStatus>(
      API_URLS.tickets.chatExecution(ticketId, executionId),
    ),

  retryChatExecution: (ticketId: string, executionId: string) =>
    apiPost<TicketChatResponse>(
      API_URLS.tickets.retryChatExecution(ticketId, executionId),
      undefined,
      { timeout: 30000 },
    ),

  conversations: (ticketId: string) =>
    apiGet<
      | TicketConversationSummary[]
      | { items: TicketConversationSummary[]; total: number }
    >(API_URLS.tickets.conversations(ticketId)),

  conversation: (ticketId: string, conversationId: string) =>
    apiGet<TicketConversationDetail>(
      API_URLS.tickets.conversation(ticketId, conversationId),
    ),

  renameConversation: (
    ticketId: string,
    conversationId: string,
    title: string,
  ) =>
    apiPatch(API_URLS.tickets.conversation(ticketId, conversationId), {
      title,
    }),

  deleteConversation: (ticketId: string, conversationId: string) =>
    apiDelete(API_URLS.tickets.conversation(ticketId, conversationId)),

  clearConversation: (ticketId: string, conversationId: string) =>
    apiDelete(
      `${API_URLS.tickets.conversation(ticketId, conversationId)}/messages`,
    ),

  workflowStatus: (
    ticketId: string,
    runId: string,
  ): Promise<{
    run_id: string;
    status: string;
    stages: Array<{
      key: string;
      label: string;
      status: string;
      description?: string;
    }>;
    error_message: string | null;
    execution_status: string | null;
    generated_at: string | null;
    draft_available: boolean;
  }> => apiGet(`${API_URLS.tickets.detail(ticketId)}/workflow-runs/${runId}`),

  resolve: (
    ticketId: string,
    toolQuery?: string,
    draftInstructions?: string,
  ): Promise<BackendTicket> =>
    apiPost<BackendTicket>(API_URLS.tickets.resolve(ticketId), undefined, {
      params: {
        ...(toolQuery ? { tool_query: toolQuery } : {}),
        ...(draftInstructions ? { draft_instructions: draftInstructions } : {}),
      },
    }),

  send: (ticketId: string): Promise<BackendTicket> =>
    apiPost<BackendTicket>(API_URLS.tickets.send(ticketId)),

  review: (
    ticketId: string,
    decision: "approve" | "edit" | "reject" | "escalate" | "resolve",
    draftResponse?: string,
  ): Promise<BackendTicket> =>
    apiPost<BackendTicket>(API_URLS.tickets.review(ticketId), undefined, {
      params: {
        decision,
        ...(draftResponse !== undefined
          ? { draft_response: draftResponse }
          : {}),
      },
    }),
};
