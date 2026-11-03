import { apiGet, apiGetPaginated, apiPost } from "../request";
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
  issue: { summary: string; category: string; priority: string; signals: string[] };
  policy: { references: string[]; evidence_available: boolean };
  knowledge_sources: { source: string; reference: string | null; excerpt: string | null }[];
  recommended_next_action: string;
  verification_requirements: string[];
  draft: { status: string; quality_passed: boolean | null; quality_issue_categories: string[]; review_status: string; human_review_required: boolean };
  analytics: { issue_category: string; policy_references: string[]; resolution_outcome: string; evidence_count: number; evidence_coverage: string; processing_duration_ms: number };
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
  duplicate_of: string | null;
  created_at: string;
  updated_at: string;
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

export const ticketsApi = {
  summary: (): Promise<TicketSummary> =>
    apiGet<TicketSummary>(API_URLS.tickets.summary),

  list: (
    params: TicketListParams = {},
  ): Promise<PaginatedResult<BackendTicket>> =>
    apiGetPaginated<BackendTicket>(API_URLS.tickets.list, {
      ...params,
    }),

  detail: (ticketId: string): Promise<BackendTicket> =>
    apiGet<BackendTicket>(API_URLS.tickets.detail(ticketId)),

  resolve: (ticketId: string, toolQuery?: string): Promise<BackendTicket> =>
    apiPost<BackendTicket>(API_URLS.tickets.resolve(ticketId), undefined, {
      params: toolQuery ? { tool_query: toolQuery } : undefined,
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
