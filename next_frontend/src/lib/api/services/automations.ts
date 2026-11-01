import { apiGet } from "../request";
import { API_URLS } from "../urls";

export interface WorkflowStage {
  key: string;
  label: string;
  status: "pending" | "running" | "completed" | "failed" | "awaiting_review" | "skipped" | string;
  started_at?: string | null;
  completed_at?: string | null;
  description?: string | null;
}

export interface WorkflowRun {
  id: string;
  ticket_id: string;
  ticket_subject: string;
  ticket_status: string;
  source: string;
  priority: string;
  category: string | null;
  status: string;
  stages: WorkflowStage[];
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowRunList {
  items: WorkflowRun[];
  total: number;
  limit: number;
  offset: number;
}

export const automationsApi = {
  runs: (params: { limit?: number; offset?: number; status?: string } = {}) =>
    apiGet<WorkflowRunList>(API_URLS.automations.runs, { params }),
  run: (runId: string) =>
    apiGet<WorkflowRun>(API_URLS.automations.run(runId)),
};
