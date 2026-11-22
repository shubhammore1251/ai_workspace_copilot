import { apiGet, apiPost } from "../request";
import { API_URLS } from "../urls";

export interface InsightsMetricSummary {
  total_tickets: number;
  total_tickets_change_pct: number | null;
  resolution_rate: number | null;
  resolution_rate_change_pp: number | null;
  avg_resolution_time_hours: number | null;
  avg_resolution_time_note: string | null;
  open_tickets: number;
  awaiting_review_tickets: number;
  escalated_tickets: number;
}

export interface InsightsOverview {
  generated_at: string;
  period_days: number;
  comparison_period_days: number;
  metrics: InsightsMetricSummary;
  ticket_volume: Array<{ date: string; incoming: number }>;
  resolution_distribution: Array<{ status: string; count: number }>;
  human_review_outcomes: Array<{ outcome: string; count: number }>;
  categories: Array<{ category: string; count: number }>;
  priorities: Array<{ priority: string; count: number }>;
  category_trends: Array<{
    category: string;
    buckets: Array<{ date: string; tickets: number }>;
    latest_bucket_tickets: number;
    previous_bucket_tickets: number;
    change_pct: number | null;
  }>;
  ai_insights: {
    status: "unavailable" | "pending" | "generating" | "available" | "failed";
    result: GeneratedInsights | null;
    generated_at: string | null;
    refresh_queued: boolean;
  };
  data_quality: {
    ticket_records_analyzed: number;
    resolution_time_available: boolean;
  };
}

export interface InsightEvidenceTicket {
  ticket_id: string;
  subject: string;
  body_excerpt: string;
  category: string | null;
  priority: string | null;
  status: string;
  created_at: string | null;
}

export interface GeneratedInsightItem {
  title: string;
  summary?: string;
  implication?: string;
  key_points?: string[];
  description?: string;
  rationale?: string;
  action_steps?: string[];
  expected_outcome?: string;
  evidence: {
    ticket_ids: string[];
    tickets: InsightEvidenceTicket[];
  };
}

export interface GeneratedInsights {
  schema_version?: string;
  status: "available" | "unavailable" | "failed";
  reason?: string;
  executive_summary: string | null;
  business_insights: GeneratedInsightItem[];
  recurring_issues: GeneratedInsightItem[];
  recommendations: GeneratedInsightItem[];
  generated_at: string;
  period_days?: number;
  model?: string;
}

export const insightsApi = {
  overview: (periodDays: number, signal?: AbortSignal) =>
    apiGet<InsightsOverview>(API_URLS.insights.overview, {
      params: { period_days: periodDays },
      signal,
    }),

  generate: (periodDays: number) =>
    apiPost<GeneratedInsights>(API_URLS.insights.generate, undefined, {
      params: { period_days: periodDays },
      timeout: 120_000,
    }),
};
