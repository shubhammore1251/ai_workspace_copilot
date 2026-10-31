import { apiGet, apiGetPaginated, apiPost } from "../request";
import { API_URLS } from "../urls";

export const ticketsApi = {
  list: (params: Record<string, unknown> = {}) =>
    apiGet<unknown>(API_URLS.tickets.list, { params }),
  create: (payload: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.tickets.create, payload),
  detail: (ticketId: string) => apiGet<unknown>(API_URLS.tickets.detail(ticketId)),
  resolve: (ticketId: string, payload?: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.tickets.resolve(ticketId), payload),
  review: (
    ticketId: string,
    decision: "approve" | "edit" | "reject" | "escalate" | "resolve",
    draftResponse?: string,
  ) =>
    apiPost<unknown>(API_URLS.tickets.review(ticketId), undefined, {
      params: {
        decision,
        ...(draftResponse ? { draft_response: draftResponse } : {}),
      },
    }),
};
