import { apiGet, apiGetPaginated, apiPost, apiDelete } from "../request";
import { API_URLS } from "../urls";
import type { PaginatedResult } from "../types";

export interface ChatMessage {
  id: string;
  role: string;
  content: string;
  created_at: string;
  [key: string]: unknown;
}

export interface ChatHistoryPage extends PaginatedResult<ChatMessage> {}

export const chatApi = {
  listConversations: (params: { limit?: number; offset?: number } = {}) =>
    apiGet<unknown>(API_URLS.conversations.list, { params }),
  createConversation: (payload: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.conversations.create, payload),
  getConversation: (conversationId: string) =>
    apiGet<unknown>(API_URLS.conversations.detail(conversationId)),
  getInitialHistory: (conversationId: string, limit = 50) =>
    apiGetPaginated<ChatMessage>(
      API_URLS.conversations.messages(conversationId),
      { limit },
    ),
  getOlderMessages: (
    conversationId: string,
    before: string,
    limit = 50,
  ) =>
    apiGetPaginated<ChatMessage>(
      API_URLS.conversations.messages(conversationId),
      { limit, before },
    ),
  sendMessage: (conversationId: string, content: string) =>
    apiPost<unknown>(API_URLS.conversations.messages(conversationId), { content }),
  listExecutions: (conversationId: string, limit = 20) =>
    apiGet<unknown>(API_URLS.conversations.executions(conversationId), {
      params: { limit },
    }),
  getExecution: (conversationId: string, executionId: string) =>
    apiGet<unknown>(
      API_URLS.conversations.execution(conversationId, executionId),
    ),
  deleteConversation: (conversationId: string) =>
    apiDelete<void>(API_URLS.conversations.detail(conversationId)),
};
