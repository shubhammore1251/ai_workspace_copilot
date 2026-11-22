import {
  CheckCircle2,
  CircleDashed,
  CircleSlash,
  Clock3,
  XCircle,
} from "lucide-react";
import type { AutomationAction, WorkflowRun } from "@/lib/api/services/automations";

export const stageOrder = [
  ["ticket_received", "Ticket received"],
  ["triage", "Triage"],
  ["knowledge_retrieval", "Knowledge retrieval"],
  ["draft_generation", "Draft generation"],
  ["human_review", "Human review"],
  ["outcome_recorded", "Outcome recorded"],
] as const;

const statusMeta: Record<
  string,
  {
    label: string;
    icon: typeof CheckCircle2;
    iconClass: string;
    badgeClass: string;
  }
> = {
  completed: {
    label: "Completed",
    icon: CheckCircle2,
    iconClass: "text-emerald-600",
    badgeClass:
      "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
  },
  executed: {
    label: "Executed",
    icon: CheckCircle2,
    iconClass: "text-emerald-600",
    badgeClass:
      "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
  },
  succeeded: {
    label: "Succeeded",
    icon: CheckCircle2,
    iconClass: "text-emerald-600",
    badgeClass:
      "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
  },
  failed: {
    label: "Failed",
    icon: XCircle,
    iconClass: "text-red-600",
    badgeClass:
      "border-red-500/20 bg-red-500/10 text-red-700 dark:text-red-400",
  },
  skipped: {
    label: "Skipped",
    icon: CircleSlash,
    iconClass: "text-slate-500",
    badgeClass: "border-border/70 bg-muted/60 text-muted-foreground",
  },
  denied: {
    label: "Denied",
    icon: CircleSlash,
    iconClass: "text-slate-500",
    badgeClass: "border-border/70 bg-muted/60 text-muted-foreground",
  },
  pending_approval: {
    label: "Awaiting approval",
    icon: Clock3,
    iconClass: "text-amber-600",
    badgeClass:
      "border-amber-500/20 bg-amber-500/10 text-amber-700 dark:text-amber-400",
  },
  awaiting_review: {
    label: "Awaiting approval",
    icon: Clock3,
    iconClass: "text-amber-600",
    badgeClass:
      "border-amber-500/20 bg-amber-500/10 text-amber-700 dark:text-amber-400",
  },
  pending: {
    label: "Pending",
    icon: CircleDashed,
    iconClass: "text-slate-500",
    badgeClass: "border-border/70 bg-muted/60 text-muted-foreground",
  },
  approved: {
    label: "Retry queued",
    icon: Clock3,
    iconClass: "text-blue-600",
    badgeClass:
      "border-blue-500/20 bg-blue-500/10 text-blue-700 dark:text-blue-400",
  },
  queued: {
    label: "Queued",
    icon: Clock3,
    iconClass: "text-blue-600",
    badgeClass:
      "border-blue-500/20 bg-blue-500/10 text-blue-700 dark:text-blue-400",
  },
  running: {
    label: "Running",
    icon: Clock3,
    iconClass: "text-blue-600",
    badgeClass:
      "border-blue-500/20 bg-blue-500/10 text-blue-700 dark:text-blue-400",
  },
};

export function getStatus(status: string) {
  return (
    statusMeta[status] ?? {
      label: status.replaceAll("_", " "),
      icon: CircleDashed,
      iconClass: "text-slate-500",
      badgeClass: "border-border/70 bg-muted/60 text-muted-foreground",
    }
  );
}

export function dateTime(value: string | null | undefined) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}


export function getRunStatus(run: WorkflowRun) {
  if (
    run.status === "failed" ||
    run.stages.some((stage) => stage.status === "failed")
  )
    return "failed";
  if (
    run.status === "awaiting_review" ||
    run.stages.some((stage) => stage.status === "awaiting_review")
  )
    return "awaiting_review";
  return run.status;
}

export type JsonSchemaProperty = {
  type?: string;
  title?: string;
  description?: string;
  enum?: unknown[];
  default?: unknown;
  format?: string;
};

export function humanizeFieldName(value: string) {
  return value
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function getRequiredActionFields(schema: Record<string, unknown> | null) {
  if (!schema) return [];
  const fields: Array<{
    name: string;
    label: string;
    description: string;
    schema: JsonSchemaProperty & {
      items?: JsonSchemaProperty;
      properties?: Record<string, JsonSchemaProperty>;
      required?: string[];
    };
  }> = [];

  const visit = (
    currentSchema: Record<string, unknown>,
    parentPath = "",
    parentLabel = "",
  ) => {
    const properties =
      currentSchema.properties && typeof currentSchema.properties === "object"
        ? (currentSchema.properties as Record<
            string,
            JsonSchemaProperty & {
              items?: JsonSchemaProperty;
              properties?: Record<string, JsonSchemaProperty>;
              required?: string[];
            }
          >)
        : {};
    const required = Array.isArray(currentSchema.required)
      ? currentSchema.required.filter(
          (item): item is string => typeof item === "string",
        )
      : [];

    for (const name of required) {
      const property = properties[name] ?? {};
      const path = parentPath ? `${parentPath}.${name}` : name;
      const label = [parentLabel, property.title || humanizeFieldName(name)]
        .filter(Boolean)
        .join(" · ");

      // Flatten required nested object properties into ordinary form fields.
      if (
        property.type === "object" &&
        property.properties &&
        Array.isArray(property.required) &&
        property.required.length > 0
      ) {
        visit(property as Record<string, unknown>, path, label);
        continue;
      }

      fields.push({
        name: path,
        label,
        description:
          typeof property.description === "string" ? property.description : "",
        schema: property,
      });
    }
  };

  visit(schema);
  return fields;
}

export function getNestedValue(
  source: Record<string, unknown>,
  path: string,
): unknown {
  return path.split(".").reduce<unknown>((value, key) => {
    if (!value || typeof value !== "object" || Array.isArray(value))
      return undefined;
    return (value as Record<string, unknown>)[key];
  }, source);
}

export function setNestedValue(
  source: Record<string, unknown>,
  path: string,
  nextValue: unknown,
): Record<string, unknown> {
  const keys = path.split(".");
  const result = { ...source };
  let target = result;
  for (const key of keys.slice(0, -1)) {
    const current = target[key];
    const nested =
      current && typeof current === "object" && !Array.isArray(current)
        ? { ...(current as Record<string, unknown>) }
        : {};
    target[key] = nested;
    target = nested;
  }
  target[keys[keys.length - 1]] = nextValue;
  return result;
}

export function getAutomationActionLabel(provider: string, toolName: string) {
  const normalizedProvider = provider.trim().toLowerCase();
  const normalizedTool = toolName.trim().toUpperCase();

  const knownActions: Record<string, string> = {
    SLACK_CHAT_POST_MESSAGE: "Send message",
    SLACK_CHAT_UPDATE: "Update message",
    SLACK_CHAT_DELETE: "Delete message",
    GMAIL_SEND_EMAIL: "Send email",
    GMAIL_CREATE_DRAFT: "Create email draft",
    HUBSPOT_CREATE_NOTE: "Create note",
    HUBSPOT_UPDATE_TICKET: "Update ticket",
    HUBSPOT_CREATE_TICKET: "Create ticket",
  };

  const knownLabel = knownActions[normalizedTool];
  if (knownLabel) return knownLabel;

  const withoutProvider = normalizedTool.startsWith(
    `${normalizedProvider.toUpperCase()}_`,
  )
    ? normalizedTool.slice(normalizedProvider.length + 1)
    : normalizedTool;

  return humanizeFieldName(withoutProvider);
}

export function getActionDescription(action: AutomationAction | undefined) {
  return (
    action?.description?.trim() ||
    "Configure the required details for this action."
  );
}

