import { apiGet, apiDelete, apiPatch, apiPost } from "../request";
import { API_URLS } from "../urls";
import type { PaginatedResult } from "../types";

export interface WorkflowStage {
  key: string;
  label: string;
  status: string;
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

export type AutomationEvent =
  | "ticket_created"
  | "ticket_urgent"
  | "ticket_escalated"
  | "ticket_resolved";

export interface AutomationConditionRule {
  field: "category" | "priority" | "status" | "source";
  operator:
    | "equals"
    | "not_equals"
    | "contains"
    | "not_contains"
    | "is_empty"
    | "is_not_empty";
  value?: string;
}

export interface AutomationConditions {
  logic: "all" | "any";
  rules: AutomationConditionRule[];
}

export interface AutomationChannel {
  id: string;
  name: string;
}

export interface HubSpotAutomationTicket {
  id: string;
  subject: string;
  description: string;
  priority: string;
  stage: string;
  pipeline: string;
}

export interface AutomationAction {
  name: string;
  user_action_id?: string;
  ticket_assistant?: boolean;
  label?: string;
  description: string;
  access?: "read" | "write";
  requires_approval?: boolean;
  input_schema: Record<string, unknown> | null;
}

export type AutomationExecutionMode = "approval" | "auto";

export interface AutomationRule {
  id: string;
  name: string;
  description: string | null;
  trigger_event: AutomationEvent;
  connection_id: string;
  provider: string;
  tool_name: string;
  arguments_template: Record<string, unknown>;
  conditions: AutomationConditions;
  is_enabled: boolean;
  execution_mode: AutomationExecutionMode;
  created_at: string;
  updated_at: string;
}

export interface AutomationExecution {
  id: string;
  rule_id: string;
  rule_name: string;
  ticket_id: string;
  ticket_subject: string;
  trigger_event: AutomationEvent;
  pending_action_id: string | null;
  status: string;
  execution_mode?: AutomationExecutionMode;
  decision?: "pending" | "approved" | "denied" | "automatic" | null;
  detail: string | null;
  error?: string | null;
  retryable?: boolean;
  failure_type?: "transient" | "permanent" | "ambiguous" | null;
  attempt_count?: number;
  result?: Record<string, unknown> | null;
  created_at: string;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function extractItems<T>(response: unknown, keys: string[]): T[] {
  if (Array.isArray(response)) return response as T[];

  const record = asRecord(response);
  if (!record) return [];

  for (const key of keys) {
    if (Array.isArray(record[key])) return record[key] as T[];
  }

  const nested = asRecord(record.data);
  if (nested) {
    for (const key of keys) {
      if (Array.isArray(nested[key])) return nested[key] as T[];
    }
  }

  return [];
}

function extractTotal(response: unknown, fallback: number): number {
  const record = asRecord(response);
  if (!record) return fallback;

  if (typeof record.total === "number") return record.total;

  const nested = asRecord(record.data);
  return typeof nested?.total === "number" ? nested.total : fallback;
}

export const automationsApi = {
  runs: async (
    params: { limit?: number; offset?: number; status?: string } = {},
  ): Promise<PaginatedResult<WorkflowRun>> => {
    // FastAPI returns { items, total, limit, offset }; normalize for the UI.
    const response = await apiGet<
      | WorkflowRun[]
      | { items: WorkflowRun[]; total: number; limit?: number; offset?: number }
    >(API_URLS.automations.runs, { params });

    const data = Array.isArray(response)
      ? response
      : Array.isArray(response?.items)
        ? response.items
        : [];
    const total = Array.isArray(response)
      ? data.length
      : Number(response?.total ?? data.length);
    const limit =
      params.limit ??
      (Array.isArray(response)
        ? data.length
        : (response?.limit ?? data.length));
    const offset =
      params.offset ?? (Array.isArray(response) ? 0 : (response?.offset ?? 0));

    return {
      data: data
        .filter((run): run is WorkflowRun =>
          Boolean(run && typeof run === "object"),
        )
        .map((run) => ({
          ...run,
          stages: Array.isArray(run.stages) ? run.stages : [],
        })),
      pagination: {
        total,
        limit,
        offset,
        has_more: offset + data.length < total,
      },
    };
  },

  run: (runId: string) => apiGet<WorkflowRun>(API_URLS.automations.run(runId)),
};

function normalizeDiscoveredActions(response: unknown) {
  const record = asRecord(response);
  const nested = asRecord(record?.data);
  const source = nested ?? record;
  return {
    provider: typeof source?.provider === "string" ? source.provider : "",
    actions: Array.isArray(source?.actions)
      ? source.actions.flatMap((action): AutomationAction[] => {
          if (typeof action === "string") {
            return [{ name: action, description: "", input_schema: null }];
          }
          const item = asRecord(action);
          if (!item || typeof item.name !== "string") return [];
          return [
            {
              name: item.name,
              user_action_id:
                typeof item.user_action_id === "string"
                  ? item.user_action_id
                  : undefined,
              ticket_assistant: item.ticket_assistant === true,
              access:
                item.access === "read" || item.access === "write"
                  ? item.access
                  : undefined,
              requires_approval: item.requires_approval === true,
              label: typeof item.label === "string" ? item.label : undefined,
              description:
                typeof item.description === "string" ? item.description : "",
              input_schema: asRecord(item.input_schema),
            },
          ];
        })
      : [],
  };
}

export const automationRulesApi = {
  hubspotTickets: async (
    connectionId: string,
  ): Promise<HubSpotAutomationTicket[]> => {
    const response = await apiGet<unknown>(
      API_URLS.automations.hubspotTickets,
      {
        params: { connection_id: connectionId, limit: 100 },
      },
    );
    return extractItems<HubSpotAutomationTicket>(response, [
      "items",
      "tickets",
      "data",
    ]);
  },

  channels: async (connectionId: string): Promise<AutomationChannel[]> => {
    const response = await apiGet<unknown>(API_URLS.automations.channels, {
      params: { connection_id: connectionId },
    });
    const record = asRecord(response);
    const nested = asRecord(record?.data);
    const source = nested ?? record;
    return Array.isArray(source?.channels)
      ? source.channels.flatMap((item): AutomationChannel[] => {
          const channel = asRecord(item);
          return channel &&
            typeof channel.id === "string" &&
            typeof channel.name === "string"
            ? [{ id: channel.id, name: channel.name }]
            : [];
        })
      : [];
  },

  actions: async (connectionId: string) => {
    const response = await apiGet<unknown>(API_URLS.automations.actions, {
      params: { connection_id: connectionId },
    });

    return normalizeDiscoveredActions(response);
  },

  ticketActions: async (connectionId: string) => {
    const response = await apiGet<unknown>(API_URLS.automations.ticketActions, {
      params: { connection_id: connectionId },
    });

    return normalizeDiscoveredActions(response);
  },

  list: async () => {
    const response = await apiGet<unknown>(API_URLS.automations.rules);

    const items = extractItems<AutomationRule>(response, [
      "items",
      "rules",
      "data",
    ]);

    const record = asRecord(response);
    const nested = asRecord(record?.data);
    const source = nested ?? record;

    return {
      items: items.filter((item) => Boolean(item && typeof item === "object")),
      supported_events: Array.isArray(source?.supported_events)
        ? (source.supported_events as AutomationEvent[])
        : [],
    };
  },

  create: (payload: Omit<AutomationRule, "id" | "created_at" | "updated_at">) =>
    apiPost<AutomationRule>(API_URLS.automations.rules, payload),

  update: (
    ruleId: string,
    payload: Partial<
      Pick<
        AutomationRule,
        | "name"
        | "description"
        | "arguments_template"
        | "conditions"
        | "execution_mode"
        | "is_enabled"
      >
    >,
  ) => apiPatch<AutomationRule>(API_URLS.automations.rule(ruleId), payload),

  remove: (ruleId: string) =>
    apiDelete<void>(API_URLS.automations.rule(ruleId)),

  approveExecution: (executionId: string) =>
    apiPost<AutomationExecution>(
      API_URLS.automations.approveExecution(executionId),
    ),

  denyExecution: (executionId: string) =>
    apiPost<AutomationExecution>(
      API_URLS.automations.denyExecution(executionId),
    ),

  retryExecution: (executionId: string) =>
    apiPost<AutomationExecution>(
      API_URLS.automations.retryExecution(executionId),
    ),

  executions: async () => {
    const response = await apiGet<unknown>(API_URLS.automations.executions);

    const items = extractItems<AutomationExecution>(response, [
      "items",
      "executions",
      "data",
    ]);

    return {
      items: items
        .filter((item) => Boolean(item && typeof item === "object"))
        .map((item) => {
          const result = asRecord(item.result);
          const attemptCount =
            typeof item.attempt_count === "number"
              ? item.attempt_count
              : typeof result?.attempt_count === "number"
                ? result.attempt_count
                : undefined;
          return { ...item, attempt_count: attemptCount };
        }),
      total: extractTotal(response, items.length),
    };
  },
};
