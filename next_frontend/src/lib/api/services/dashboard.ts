import { apiGet } from "../request";
import { API_URLS } from "../urls";

export interface DashboardSummary {
  generated_at: string;
  cache_ttl_seconds: number;
  cache: { hit: boolean; ttl_seconds: number };
  tickets: {
    total: number;
    open: number;
    pending_review: number;
    resolved_today: number;
    resolved_change_pct: number | null;
    resolved_yesterday: number;
    resolved_previous_day: number;
  };
  ticket_volume_last_7_days: Array<{
    date: string;
    incoming: number;
    resolved: number;
  }>;
  tickets_by_category: Array<{ category: string; count: number }>;
  metric_notes: string[];
}

export interface DashboardTicket {
  id: string;
  subject: string;
  customer_email: string | null;
  status: string;
  priority: string;
  category: string | null;
  source: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface DashboardActivity {
  id: string;
  title: string;
  detail: string;
  status: string;
  category?: string | null;
  priority?: string | null;
  occurred_at: string | null;
  kind: string;
}

export const dashboardApi = {
  summary: () => apiGet<DashboardSummary>(API_URLS.dashboard.summary),
  recentTickets: () =>
    apiGet<{ items: DashboardTicket[]; generated_at: string }>(
      API_URLS.dashboard.recentTickets,
    ),
  aiActivity: () =>
    apiGet<{ items: DashboardActivity[]; generated_at: string }>(
      API_URLS.dashboard.aiActivity,
    ),
};
