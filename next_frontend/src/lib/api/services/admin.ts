import { apiClient } from "../client";

export interface AdminMfaStatus {
  is_admin: boolean;
  mfa_enabled: boolean;
  mfa_verified: boolean;
}

export interface AdminMfaSetup {
  secret: string;
  otpauth_uri: string;
  qr_code_data_url: string;
}

export interface AdminPlatformOverview {
  total_users: number;
  total_workspaces: number;
  total_tickets: number;
  total_security_incidents: number;
}

export interface AdminUsageTicket {
  ticket_id: string;
  subject: string;
  status: string;
  created_at: string;
  llm_calls: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number | null;
  unpriced_calls: number;
  feature_breakdown?: AdminUsageFeatureSummary[];
}

export interface AdminUsageFeatureSummary {
  feature: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number | null;
}

export interface AdminUsageOperationSummary {
  operation: string;
  raw_operation: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number | null;
  priced_calls: number;
}

export interface AdminUsageTicketPage {
  items: AdminUsageTicket[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface AdminUsageCall {
  id: string;
  execution_id: string | null;
  created_at: string;
  provider: string;
  model: string;
  workflow: string;
  agent_name: string;
  operation: string;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  estimated_cost_usd: number | null;
  latency_ms: number | null;
  status: string;
  prompt_components: Record<string, number | boolean> | null;
  feature: string;
  operation_label?: string;
}

export interface SecurityIncident {
  id: string;
  category: string;
  severity: string;
  source: string;
  reason: string;
  excerpt: string | null;
  status: string;
  created_at: string;
}

type ApiEnvelope<T> = { success?: boolean; data?: T };

type TicketPagePayload =
  | AdminUsageTicket[]
  | Partial<AdminUsageTicketPage>
  | { results?: AdminUsageTicket[]; count?: number; total_pages?: number }
  | null
  | undefined;

function unwrapApiData<T>(response: { data?: ApiEnvelope<T> | T }): T {
  const body = response?.data;
  if (body && typeof body === "object" && "data" in body) {
    return (body as ApiEnvelope<T>).data as T;
  }
  return body as T;
}

function normalizeUsageTicketPage(
  payload: TicketPagePayload,
  requestedPage = 1,
  requestedPageSize = 25,
): AdminUsageTicketPage {
  if (Array.isArray(payload)) {
    return {
      items: payload,
      total: payload.length,
      page: requestedPage,
      page_size: requestedPageSize,
      pages: 1,
    };
  }

  const record = (payload ?? {}) as {
    items?: AdminUsageTicket[];
    results?: AdminUsageTicket[];
    total?: number;
    count?: number;
    page?: number;
    page_size?: number;
    limit?: number;
    pages?: number;
    total_pages?: number;
  };
  const items = Array.isArray(record.items)
    ? record.items
    : Array.isArray(record.results)
      ? record.results
      : [];
  const total = Number(record.total ?? record.count ?? items.length);
  const page = Number(record.page ?? requestedPage);
  const pageSize = Number(
    record.page_size ?? record.limit ?? requestedPageSize,
  );
  const calculatedPages = Math.ceil(total / Math.max(1, pageSize));
  const pages = Number(record.pages ?? record.total_pages ?? calculatedPages);

  return {
    items,
    total: Number.isFinite(total) ? total : items.length,
    page: Number.isFinite(page) ? page : requestedPage,
    page_size:
      Number.isFinite(pageSize) && pageSize > 0 ? pageSize : requestedPageSize,
    pages: Number.isFinite(pages) && pages > 0 ? pages : 1,
  };
}

export const adminApi = {
  mfaStatus: async () =>
    (await apiClient.get<{ data: AdminMfaStatus }>("/admin/mfa/status")).data
      .data,
  setupMfa: async () =>
    (await apiClient.post<{ data: AdminMfaSetup }>("/admin/mfa/setup")).data
      .data,
  verifyMfa: async (code: string) =>
    (await apiClient.post("/admin/mfa/verify", { code })).data,
  challengeMfa: async (code: string) =>
    (await apiClient.post("/admin/mfa/challenge", { code })).data,
  overview: async () =>
    (await apiClient.get<{ data: AdminPlatformOverview }>("/admin/overview"))
      .data.data,
  incidents: async () =>
    (
      await apiClient.get<{ data: SecurityIncident[] }>(
        "/admin/security/incidents",
      )
    ).data.data,
  updateIncident: async (id: string, status: string) =>
    (await apiClient.patch(`/admin/security/incidents/${id}`, { status })).data,
  llmUsage: async (days = 30) =>
    (
      await apiClient.get<{ data: Record<string, unknown> }>(
        "/admin/llm-usage",
        { params: { days } },
      )
    ).data.data,
  usageTickets: async (
    params: {
      page?: number;
      page_size?: number;
      search?: string;
      days?: number;
    } = {},
  ): Promise<AdminUsageTicketPage> => {
    const response = await apiClient.get<
      ApiEnvelope<TicketPagePayload> | TicketPagePayload
    >("/admin/llm-usage/tickets", { params });
    const payload = unwrapApiData(response);
    return normalizeUsageTicketPage(
      payload,
      params.page ?? 1,
      params.page_size ?? 25,
    );
  },
  usageTicketDetail: async (ticketId: string) =>
    (
      await apiClient.get<{
        data: {
          ticket: AdminUsageTicket;
          feature_breakdown: AdminUsageFeatureSummary[];
          operation_breakdown: AdminUsageOperationSummary[];
          calls: AdminUsageCall[];
        };
      }>(`/admin/llm-usage/tickets/${ticketId}`)
    ).data.data,
  requestPasswordReset: async () =>
    (await apiClient.post("/admin/account/password/request")).data,
  confirmPasswordReset: async (code: string, newPassword: string) =>
    (
      await apiClient.post("/admin/account/password/confirm", {
        code,
        new_password: newPassword,
      })
    ).data,
  setupMfaReplacement: async () =>
    (await apiClient.post<{ data: AdminMfaSetup }>("/admin/mfa/replace/setup"))
      .data.data,
  verifyMfaReplacement: async (code: string) =>
    (await apiClient.post("/admin/mfa/replace/verify", { code })).data,
};

export type UsageLimitKey =
  | "workspace_documents"
  | "workspace_document_size_mb"
  | "ticket_attachments_per_request"
  | "conversation_attachments"
  | "tickets_per_day"
  | "api_ingestion_batch"
  | "email_ingestion_per_run"
  | "chat_messages_per_conversation"
  | "chat_messages_per_day"
  | "successful_tool_executions_per_conversation"
  | "automation_rules";

export type UsageLimitConfiguration = {
  limits: Record<UsageLimitKey, number>;
  defaults: Record<UsageLimitKey, number>;
  users: Array<{ id: string; email: string; full_name: string }>;
  timezone: "UTC";
  reset_policy: string;
};

export type UserUsageAccess = {
  user: { id: string; email: string; full_name: string };
  unlimited_access: boolean;
  limit_overrides: Partial<Record<UsageLimitKey, number>>;
  note: string | null;
};

export const usageLimitsAdminApi = {
  get: async () =>
    (
      await apiClient.get<{ data: UsageLimitConfiguration }>(
        "/admin/usage-limits",
      )
    ).data.data,
  update: async (limits: Record<UsageLimitKey, number>) =>
    (await apiClient.put("/admin/usage-limits", { limits })).data,
  getUser: async (userId: string) =>
    (
      await apiClient.get<{ data: UserUsageAccess }>(
        `/admin/usage-limits/users/${userId}`,
      )
    ).data.data,
  updateUser: async (
    userId: string,
    payload: {
      unlimited_access: boolean;
      limit_overrides: Partial<Record<UsageLimitKey, number>>;
      note: string | null;
    },
  ) =>
    (await apiClient.put(`/admin/usage-limits/users/${userId}`, payload)).data,
  myUsage: async () =>
    (
      await apiClient.get<{ data: Record<string, unknown> }>(
        "/admin/usage-limits/me",
      )
    ).data.data,
};
