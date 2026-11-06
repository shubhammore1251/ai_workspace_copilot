import {
  apiGet,
  apiGetPaginated,
  apiPost,
  apiDelete,
  apiPatch,
} from "../request";
import { API_URLS } from "../urls";
import type { PaginatedResult } from "../types";

export interface ChatMessageFile {
  id: string;
  original_filename: string;
  size_bytes: number;
  ingestion_status: "pending" | "processing" | "completed" | "failed" | string;
  download_url?: string | null;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | string;
  content: string;
  created_at: string;
  tool_selection?: { connection_id: string; action_name: string } | null;
  files?: ChatMessageFile[];
  artifacts?: unknown[];
}

export interface ChatConversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatConversationDetail extends ChatConversation {
  messages: ChatMessage[];
}

export interface ChatCitation {
  file_id?: string | null;
  filename?: string | null;
  location?: string | null;
  citation?: string | null;
  score?: number | null;
  retrieval_method?: string | null;
  source?: string | null;
  url?: string | null;
  title?: string | null;
}

export interface ChatExecutionAccepted {
  execution_id: string;
  conversation_id: string;
  status: string;
  user_message: ChatMessage;
  created_at: string;
}

export interface ChatExecutionStatus {
  execution_id: string;
  conversation_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled" | string;
  user_message: ChatMessage;
  assistant_message?: ChatMessage | null;
  citations: ChatCitation[];
  execution?: Record<string, unknown> | null;
  error?: string | null;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface ChatExecutionList {
  items: ChatExecutionStatus[];
  total: number;
}

export interface ChatConversationList {
  items: ChatConversation[];
  total: number;
}

export interface ChatHistoryPage extends PaginatedResult<ChatMessage> {}

export const chatApi = {
  /**
   * Backend returns the conversation array inside the API envelope:
   * { success: true, data: [...], meta: {...} }
   *
   * apiGetPaginated unwraps that envelope and returns:
   * { data: [...], pagination: {...} }
   */
  listConversations: async (
    params: { limit?: number; offset?: number } = {},
  ): Promise<ChatConversationList> => {
    const limit = params.limit ?? 30;
    const offset = params.offset ?? 0;

    const response = await apiGetPaginated<ChatConversation>(
      API_URLS.conversations.list,
      { limit, offset },
    );

    const items = Array.isArray(response.data) ? response.data : [];
    const pagination = response.pagination;

    const total =
      pagination?.total ??
      (pagination?.has_more
        ? offset + items.length + 1
        : offset + items.length);

    return {
      items,
      total,
    };
  },

  createConversation: (payload: { title?: string }) =>
    apiPost<ChatConversation>(API_URLS.conversations.create, payload),

  getConversation: (conversationId: string) =>
    apiGet<ChatConversationDetail>(
      API_URLS.conversations.detail(conversationId),
    ),

  updateConversationTitle: (conversationId: string, title: string) =>
    apiPatch<ChatConversation>(API_URLS.conversations.detail(conversationId), {
      title,
    }),

  getInitialHistory: (conversationId: string, limit = 30) =>
    apiGetPaginated<ChatMessage>(
      API_URLS.conversations.messages(conversationId),
      { limit },
    ),

  getOlderMessages: (conversationId: string, before: string, limit = 30) =>
    apiGetPaginated<ChatMessage>(
      API_URLS.conversations.messages(conversationId),
      { limit, before },
    ),

  sendMessage: (
    conversationId: string,
    content: string,
    fileIds: string[] = [],
    selectedConnectionId?: string | null,
    selectedActionName?: string | null,
  ) =>
    apiPost<
      ChatExecutionAccepted,
      {
        content: string;
        file_ids: string[];
        selected_connection_id?: string | null;
        selected_action_name?: string | null;
      }
    >(API_URLS.conversations.messages(conversationId), {
      content,
      file_ids: fileIds,
      selected_connection_id: selectedConnectionId ?? null,
      selected_action_name: selectedActionName ?? null,
    }),

  listExecutions: (conversationId: string, limit = 20) =>
    apiGet<ChatExecutionList>(
      API_URLS.conversations.executions(conversationId),
      { params: { limit } },
    ),

  getExecution: (conversationId: string, executionId: string) =>
    apiGet<ChatExecutionStatus>(
      API_URLS.conversations.execution(conversationId, executionId),
    ),

  deleteConversation: (conversationId: string) =>
    apiDelete<void>(API_URLS.conversations.detail(conversationId)),
};
