"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CircleDashed,
  CircleSlash,
  Clock3,
  Plus,
  RefreshCw,
  Settings2,
  Trash2,
  XCircle,
} from "lucide-react";
import {
  EmptyState,
  ErrorState,
  PageHeader,
  Panel,
} from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { AutomationRulesList } from "@/components/automations/automation-rules-list";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  connectorsApi,
  type ConnectorConnection,
} from "@/lib/api/services/connectors";
import {
  automationRulesApi,
  automationsApi,
  type AutomationEvent,
  type AutomationExecution,
  type AutomationRule,
  type AutomationConditions,
  type AutomationConditionRule,
  type AutomationChannel,
  type AutomationAction,
  type HubSpotAutomationTicket,
  type AutomationExecutionMode,
  type WorkflowRun,
  type WorkflowStage,
} from "@/lib/api/services/automations";

const stageOrder = [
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

function getStatus(status: string) {
  return (
    statusMeta[status] ?? {
      label: status.replaceAll("_", " "),
      icon: CircleDashed,
      iconClass: "text-slate-500",
      badgeClass: "border-border/70 bg-muted/60 text-muted-foreground",
    }
  );
}

function dateTime(value: string | null | undefined) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function Badge({
  children,
  className,
}: {
  children: React.ReactNode;
  className: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] leading-4 font-medium capitalize",
        className,
      )}
    >
      {children}
    </span>
  );
}

function getRunStatus(run: WorkflowRun) {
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

type JsonSchemaProperty = {
  type?: string;
  title?: string;
  description?: string;
  enum?: unknown[];
  default?: unknown;
  format?: string;
};

function humanizeFieldName(value: string) {
  return value
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function getRequiredActionFields(schema: Record<string, unknown> | null) {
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

function getNestedValue(
  source: Record<string, unknown>,
  path: string,
): unknown {
  return path.split(".").reduce<unknown>((value, key) => {
    if (!value || typeof value !== "object" || Array.isArray(value))
      return undefined;
    return (value as Record<string, unknown>)[key];
  }, source);
}

function setNestedValue(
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

function getAutomationActionLabel(provider: string, toolName: string) {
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

function getActionDescription(action: AutomationAction | undefined) {
  return (
    action?.description?.trim() ||
    "Configure the required details for this action."
  );
}

export default function AutomationsPage() {
  const [activeTab, setActiveTab] = useState<"rules" | "workflows">("rules");
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [totalRuns, setTotalRuns] = useState(0);
  const [expandedRun, setExpandedRun] = useState<string | null>(null);
  const [runsLoading, setRunsLoading] = useState(true);
  const [runsError, setRunsError] = useState<string | null>(null);

  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [executions, setExecutions] = useState<AutomationExecution[]>([]);
  const [connections, setConnections] = useState<ConnectorConnection[]>([]);
  const [activityLoading, setActivityLoading] = useState(true);
  const [activityError, setActivityError] = useState<string | null>(null);

  const [showRuleForm, setShowRuleForm] = useState(false);
  const [ruleName, setRuleName] = useState("");
  const [executionMode, setExecutionMode] =
    useState<AutomationExecutionMode>("approval");
  const [decisionBusyId, setDecisionBusyId] = useState<string | null>(null);
  const [retryBusyId, setRetryBusyId] = useState<string | null>(null);
  const [decisionError, setDecisionError] = useState<string | null>(null);
  const [triggerEvent, setTriggerEvent] =
    useState<AutomationEvent>("ticket_created");
  const [connectionId, setConnectionId] = useState("");
  const [toolName, setToolName] = useState("");
  const [availableActions, setAvailableActions] = useState<AutomationAction[]>(
    [],
  );
  const [loadingActions, setLoadingActions] = useState(false);
  // Keep structured values in state; the selected action schema drives the form.
  const [argumentValues, setArgumentValues] = useState<Record<string, unknown>>(
    {},
  );
  const [conditions, setConditions] = useState<AutomationConditions>({
    logic: "all",
    rules: [],
  });
  const [channels, setChannels] = useState<AutomationChannel[]>([]);
  const [channelsLoading, setChannelsLoading] = useState(false);
  const [hubspotTickets, setHubspotTickets] = useState<
    HubSpotAutomationTicket[]
  >([]);
  const [hubspotTicketsLoading, setHubspotTicketsLoading] = useState(false);
  const [savingRule, setSavingRule] = useState(false);
  const [ruleError, setRuleError] = useState<string | null>(null);
  const [ruleBusyId, setRuleBusyId] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    setRunsLoading(true);
    setRunsError(null);
    try {
      const response = await automationsApi.runs({ limit: 50, offset: 0 });
      const items = Array.isArray(response?.data) ? response.data : [];
      setRuns(items);
      setTotalRuns(response?.pagination?.total ?? items.length);
      setExpandedRun((current) =>
        current && items.some((run) => run.id === current)
          ? current
          : (items[0]?.id ?? null),
      );
    } catch (error) {
      setRunsError(
        error instanceof Error
          ? error.message
          : "Unable to load workflow runs.",
      );
    } finally {
      setRunsLoading(false);
    }
  }, []);

  const refreshExecutions = useCallback(async () => {
    try {
      const response = await automationRulesApi.executions();
      setExecutions(Array.isArray(response?.items) ? response.items : []);
    } catch {
      // Keep the last known activity visible; the next poll can recover.
    }
  }, []);

  const loadManagementData = useCallback(async () => {
    setActivityLoading(true);
    setActivityError(null);
    try {
      const [ruleResult, connectionResult, executionResult] = await Promise.all(
        [
          automationRulesApi.list(),
          connectorsApi.connections(),
          automationRulesApi.executions(),
        ],
      );
      setRules(Array.isArray(ruleResult?.items) ? ruleResult.items : []);
      setExecutions(
        Array.isArray(executionResult?.items) ? executionResult.items : [],
      );
      const availableConnections = Array.isArray(connectionResult?.connections)
        ? connectionResult.connections.filter(
            (connection) =>
              connection.status === "connected" &&
              connection.purpose === "general",
          )
        : [];
      setConnections(availableConnections);
      setConnectionId((current) =>
        availableConnections.some((item) => item.id === current)
          ? current
          : (availableConnections[0]?.id ?? ""),
      );
    } catch (error) {
      setActivityError(
        error instanceof Error
          ? error.message
          : "Unable to load automation configuration.",
      );
    } finally {
      setActivityLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRuns();
    void loadManagementData();
  }, [loadRuns, loadManagementData]);

  const hasInFlightExecutions = executions.some((execution) =>
    ["approved", "queued", "running"].includes(execution.status),
  );

  useEffect(() => {
    if (!hasInFlightExecutions) return;

    const intervalId = window.setInterval(() => {
      void refreshExecutions();
    }, 3000);

    return () => window.clearInterval(intervalId);
  }, [hasInFlightExecutions, refreshExecutions]);

  useEffect(() => {
    if (!connectionId) {
      setAvailableActions([]);
      setToolName("");
      return;
    }
    let active = true;
    setLoadingActions(true);
    automationRulesApi
      .actions(connectionId)
      .then((result) => {
        if (!active) return;
        setAvailableActions(
          Array.isArray(result.actions) ? result.actions : [],
        );
        setToolName((current) =>
          result.actions.some((action) => action.name === current)
            ? current
            : "",
        );
      })
      .catch((error) => {
        if (active)
          setRuleError(
            error instanceof Error
              ? error.message
              : "Unable to discover integration actions.",
          );
      })
      .finally(() => {
        if (active) setLoadingActions(false);
      });
    return () => {
      active = false;
    };
  }, [connectionId]);

  useEffect(() => {
    if (!connectionId) {
      setChannels([]);
      return;
    }
    let active = true;
    setChannelsLoading(true);
    automationRulesApi
      .channels(connectionId)
      .then((items) => {
        if (active) setChannels(items);
      })
      .catch(() => {
        if (active) setChannels([]);
      })
      .finally(() => {
        if (active) setChannelsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [connectionId]);

  const selectedRuleConnection = connections.find(
    (connection) => connection.id === connectionId,
  );
  const isHubSpotAction =
    selectedRuleConnection?.provider === "hubspot" &&
    [
      "HUBSPOT_CREATE_TICKET",
      "HUBSPOT_UPDATE_TICKET",
      "HUBSPOT_CREATE_NOTE",
    ].includes(toolName);

  useEffect(() => {
    const needsTicketSelection =
      selectedRuleConnection?.provider === "hubspot" &&
      ["HUBSPOT_UPDATE_TICKET", "HUBSPOT_CREATE_NOTE"].includes(toolName);
    if (!connectionId || !needsTicketSelection) {
      setHubspotTickets([]);
      return;
    }
    let active = true;
    setHubspotTicketsLoading(true);
    automationRulesApi
      .hubspotTickets(connectionId)
      .then((items) => {
        if (active) setHubspotTickets(items);
      })
      .catch((error) => {
        if (active) {
          setHubspotTickets([]);
          setRuleError(
            error instanceof Error
              ? error.message
              : "Unable to load HubSpot tickets.",
          );
        }
      })
      .finally(() => {
        if (active) setHubspotTicketsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [connectionId, selectedRuleConnection?.provider, toolName]);

  const addCondition = () =>
    setConditions((current) => ({
      ...current,
      rules: [
        ...current.rules,
        { field: "category", operator: "equals", value: "" },
      ],
    }));

  const updateCondition = (
    index: number,
    patch: Partial<AutomationConditionRule>,
  ) =>
    setConditions((current) => ({
      ...current,
      rules: current.rules.map((rule, i) =>
        i === index ? { ...rule, ...patch } : rule,
      ),
    }));

  const createRule = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setRuleError(null);
    const normalizedRuleName = ruleName.trim();
    if (normalizedRuleName.length < 2 || normalizedRuleName.length > 120) {
      setRuleError("Rule name must contain between 2 and 120 characters.");
      const nameInput = document.getElementById("automation-rule-name");
      nameInput?.scrollIntoView({ behavior: "smooth", block: "center" });
      nameInput?.focus();
      return;
    }
    if (/[<>]/.test(normalizedRuleName)) {
      setRuleError("Rule name must not contain HTML markup.");
      const nameInput = document.getElementById("automation-rule-name");
      nameInput?.scrollIntoView({ behavior: "smooth", block: "center" });
      nameInput?.focus();
      return;
    }
    setSavingRule(true);
    try {
      const selectedConnection = connections.find(
        (connection) => connection.id === connectionId,
      );
      if (!selectedConnection)
        throw new Error(
          "Connect a general-purpose integration before creating a rule.",
        );
      if (!toolName) throw new Error("Select an available write action.");
      const selectedAction = availableActions.find(
        (action) => action.name === toolName,
      );
      if (!selectedAction) throw new Error("Select a supported action.");
      if (selectedConnection.provider === "hubspot") {
        const focusInvalid = (id: string, message: string) => {
          setRuleError(message);
          const input = document.getElementById(id);
          input?.scrollIntoView({ behavior: "smooth", block: "center" });
          input?.focus();
        };
        if (
          toolName === "HUBSPOT_UPDATE_TICKET" ||
          toolName === "HUBSPOT_CREATE_NOTE"
        ) {
          if (!String(argumentValues.hubspot_ticket_id || "").trim()) {
            focusInvalid(
              "automation-hubspot-ticket",
              "Select a HubSpot ticket.",
            );
            return;
          }
        }
        if (
          toolName === "HUBSPOT_CREATE_NOTE" &&
          !String(argumentValues.note_body || "").trim()
        ) {
          focusInvalid(
            "automation-hubspot-note-body",
            "Internal note content is required.",
          );
          return;
        }
        if (toolName === "HUBSPOT_UPDATE_TICKET") {
          const hasUpdate = ["subject", "description", "stage"].some((key) =>
            String(argumentValues[key] || "").trim(),
          );
          if (!hasUpdate) {
            focusInvalid(
              "automation-hubspot-update-subject",
              "Enter at least one field to update.",
            );
            return;
          }
        }
      } else {
        const requiredFields = getRequiredActionFields(
          selectedAction.input_schema,
        );
        const missingField = requiredFields.find((field) => {
          const value = getNestedValue(argumentValues, field.name);
          return (
            value === undefined ||
            value === null ||
            (typeof value === "string" && !value.trim()) ||
            (Array.isArray(value) && value.length === 0)
          );
        });
        if (missingField) {
          setRuleError(`${missingField.label} is required.`);
          const missingInput = document.getElementById(
            `automation-action-${missingField.name}`,
          );
          missingInput?.scrollIntoView({ behavior: "smooth", block: "center" });
          missingInput?.focus();
          return;
        }
      }
      await automationRulesApi.create({
        name: normalizedRuleName,
        description: null,
        trigger_event: triggerEvent,
        connection_id: connectionId,
        provider: selectedConnection.provider,
        tool_name: toolName,
        arguments_template: argumentValues,
        conditions,
        is_enabled: true,
        execution_mode: executionMode,
      });
      setRuleName("");
      setExecutionMode("approval");
      setToolName("");
      setArgumentValues({});
      setConditions({ logic: "all", rules: [] });
      setShowRuleForm(false);
      await loadManagementData();
    } catch (error) {
      setRuleError(
        error instanceof Error
          ? error.message
          : "Unable to create automation rule.",
      );
    } finally {
      setSavingRule(false);
    }
  };

  const updateRule = async (rule: AutomationRule, enabled: boolean) => {
    setRuleBusyId(rule.id);
    setRuleError(null);
    try {
      await automationRulesApi.update(rule.id, { is_enabled: enabled });
      await loadManagementData();
    } catch (error) {
      setRuleError(
        error instanceof Error
          ? error.message
          : "Unable to update automation rule.",
      );
    } finally {
      setRuleBusyId(null);
    }
  };

  const deleteRule = async (rule: AutomationRule) => {
    setRuleBusyId(rule.id);
    setRuleError(null);
    try {
      await automationRulesApi.remove(rule.id);
      await loadManagementData();
    } catch (error) {
      setRuleError(
        error instanceof Error
          ? error.message
          : "Unable to delete automation rule.",
      );
    } finally {
      setRuleBusyId(null);
    }
  };

  const decideExecution = async (
    execution: AutomationExecution,
    decision: "approve" | "deny",
  ) => {
    setDecisionBusyId(execution.id);
    setDecisionError(null);
    try {
      if (decision === "approve")
        await automationRulesApi.approveExecution(execution.id);
      else await automationRulesApi.denyExecution(execution.id);
      await loadManagementData();
    } catch (error) {
      setDecisionError(
        error instanceof Error
          ? error.message
          : `Unable to ${decision} automation execution.`,
      );
    } finally {
      setDecisionBusyId(null);
    }
  };

  const retryExecution = async (execution: AutomationExecution) => {
    setRetryBusyId(execution.id);
    setDecisionError(null);
    try {
      await automationRulesApi.retryExecution(execution.id);
      await loadManagementData();
    } catch (error) {
      setDecisionError(
        error instanceof Error
          ? error.message
          : "Unable to retry automation execution.",
      );
    } finally {
      setRetryBusyId(null);
    }
  };

  const enabledRules = rules.filter((rule) => rule.is_enabled).length;
  const pendingApprovals = executions.filter(
    (item) =>
      item.status === "pending_approval" || item.status === "awaiting_review",
  ).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Automations"
        description="Create event-driven actions and monitor how support workflows run. External write actions require approval."
        actions={
          <Button
            variant="outline"
            onClick={() => {
              void loadManagementData();
              void loadRuns();
            }}
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Refresh all
          </Button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Automation rules</p>
          <p className="mt-1 text-2xl font-semibold">{rules.length}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            {enabledRules} enabled
          </p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Recent actions</p>
          <p className="mt-1 text-2xl font-semibold">{executions.length}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Recorded automation executions
          </p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Awaiting approval</p>
          <p className="mt-1 text-2xl font-semibold">{pendingApprovals}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Actions requiring a decision
          </p>
        </div>
      </div>

      <div
        className="flex flex-col gap-1 border-b sm:flex-row sm:items-center sm:gap-2"
        role="tablist"
        aria-label="Automation views"
      >
        <button
          type="button"
          role="tab"
          id="automation-rules-tab"
          aria-selected={activeTab === "rules"}
          aria-controls="automation-rules-panel"
          onClick={() => setActiveTab("rules")}
          className={cn(
            "inline-flex items-center justify-center gap-2 border-b-2 px-4 py-3 text-sm font-medium transition-colors",
            activeTab === "rules"
              ? "border-primary text-primary"
              : "border-transparent text-muted-foreground hover:text-foreground",
          )}
        >
          <Settings2 className="h-4 w-4" /> Automation rules
          <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
            {rules.length}
          </span>
        </button>
        <button
          type="button"
          role="tab"
          id="automation-workflows-tab"
          aria-selected={activeTab === "workflows"}
          aria-controls="automation-workflows-panel"
          onClick={() => setActiveTab("workflows")}
          className={cn(
            "inline-flex items-center justify-center gap-2 border-b-2 px-4 py-3 text-sm font-medium transition-colors",
            activeTab === "workflows"
              ? "border-primary text-primary"
              : "border-transparent text-muted-foreground hover:text-foreground",
          )}
        >
          <CircleDashed className="h-4 w-4" /> Ticket workflow runs
          <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
            {totalRuns}
          </span>
        </button>
      </div>

      {activeTab === "rules" ? (
        <div
          role="tabpanel"
          id="automation-rules-panel"
          aria-labelledby="automation-rules-tab"
          className="space-y-6"
        >
          <Panel
            title="Automation rules"
            description="Define what should happen when a support ticket changes."
            action={
              <Button
                onClick={() => {
                  setShowRuleForm(true);
                  setRuleError(null);
                }}
              >
                <Plus className="mr-2 h-4 w-4" />
                Create rule
              </Button>
            }
          >
            <Dialog open={showRuleForm} onOpenChange={setShowRuleForm}>
              <DialogContent className="max-h-[90vh] overflow-hidden rounded-xl bg-popover p-0 sm:max-w-4xl">
                <div className="max-h-[90vh] overflow-y-auto overscroll-contain p-5">
                  <form
                    onSubmit={(event) => void createRule(event)}
                    className="space-y-4"
                  >
                    <div className="mb-4 flex items-center gap-2">
                      <Settings2 className="h-4 w-4 text-muted-foreground" />
                      <div className="space-y-1">
                        <DialogTitle className="text-sm font-semibold">
                          New automation rule
                        </DialogTitle>
                        <DialogDescription>
                          Choose a trigger, connected integration and action for
                          this rule.
                        </DialogDescription>
                      </div>
                    </div>
                    <div className="grid gap-4 md:grid-cols-2">
                      <label className="space-y-1.5 text-sm font-medium">
                        Rule name
                        <input
                          id="automation-rule-name"
                          required
                          minLength={2}
                          maxLength={120}
                          autoComplete="off"
                          value={ruleName}
                          onChange={(event) => setRuleName(event.target.value)}
                          placeholder="Notify team about new tickets"
                          className="h-10 w-full rounded-md border bg-background px-3 font-normal"
                        />
                      </label>
                      <label className="space-y-1.5 text-sm font-medium">
                        When this happens
                        <select
                          value={triggerEvent}
                          onChange={(event) =>
                            setTriggerEvent(
                              event.target.value as AutomationEvent,
                            )
                          }
                          className="h-10 w-full rounded-md border bg-background px-3 font-normal"
                        >
                          <option value="ticket_created">
                            A ticket is created
                          </option>
                          <option value="ticket_urgent">
                            A ticket is marked urgent
                          </option>
                          <option value="ticket_escalated">
                            A ticket is escalated
                          </option>
                          <option value="ticket_resolved">
                            A ticket is resolved
                          </option>
                        </select>
                      </label>
                      <label className="space-y-1.5 text-sm font-medium">
                        Execution mode
                        <select
                          value={executionMode}
                          onChange={(event) =>
                            setExecutionMode(
                              event.target.value as AutomationExecutionMode,
                            )
                          }
                          className="h-10 w-full rounded-md border bg-background px-3 font-normal"
                        >
                          <option value="approval">
                            Require approval (recommended)
                          </option>
                          <option value="auto">Run automatically</option>
                        </select>
                        <span className="block text-xs font-normal text-muted-foreground">
                          {executionMode === "approval"
                            ? "The action waits for an explicit approval before contacting the connected service."
                            : "The action executes automatically when the rule matches."}
                        </span>
                      </label>
                      <label className="space-y-1.5 text-sm font-medium">
                        Connected integration
                        <select
                          required
                          value={connectionId}
                          onChange={(event) => {
                            setConnectionId(event.target.value);
                            setToolName("");
                            setArgumentValues({});
                            setHubspotTickets([]);
                          }}
                          className="h-10 w-full rounded-md border bg-background px-3 font-normal"
                        >
                          <option value="">Select an integration</option>
                          {connections.map((connection) => (
                            <option key={connection.id} value={connection.id}>
                              {connection.provider} · {connection.display_name}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="space-y-1.5 text-sm font-medium">
                        Action to run
                        <select
                          required
                          value={toolName}
                          onChange={(event) => {
                            const nextTool = event.target.value;
                            setToolName(nextTool);
                            if (nextTool === "HUBSPOT_CREATE_TICKET") {
                              setArgumentValues({
                                subject: "",
                                description: "",
                                stage: "pending",
                              });
                            } else if (nextTool === "HUBSPOT_UPDATE_TICKET") {
                              setArgumentValues({
                                hubspot_ticket_id: "",
                                subject: "",
                                description: "",
                                stage: "",
                              });
                            } else if (nextTool === "HUBSPOT_CREATE_NOTE") {
                              setArgumentValues({
                                hubspot_ticket_id: "",
                                note_body: "",
                              });
                            } else {
                              setArgumentValues({});
                            }
                          }}
                          disabled={
                            !connectionId ||
                            loadingActions ||
                            availableActions.length === 0
                          }
                          className="h-10 w-full rounded-md border bg-background px-3 font-mono text-xs font-normal"
                        >
                          <option value="">
                            {loadingActions
                              ? "Loading available actions…"
                              : availableActions.length
                                ? "Choose an action"
                                : "No actions available"}
                          </option>
                          {availableActions.map((action) => (
                            <option key={action.name} value={action.name}>
                              {action.label || humanizeFieldName(action.name)}
                            </option>
                          ))}
                        </select>
                      </label>
                      {toolName &&
                        (() => {
                          const selectedAction = availableActions.find(
                            (action) => action.name === toolName,
                          );
                          const requiredFields = getRequiredActionFields(
                            selectedAction?.input_schema ?? null,
                          );
                          return (
                            <section className="md:col-span-2 space-y-3 rounded-lg border bg-muted/20 p-3">
                              <div>
                                <p className="text-sm font-semibold">
                                  {selectedAction?.label ||
                                    humanizeFieldName(toolName)}
                                </p>
                                <p className="mt-1 text-sm text-muted-foreground">
                                  {getActionDescription(selectedAction)}
                                </p>
                              </div>
                              {isHubSpotAction ? (
                                <div className="space-y-4">
                                  {toolName === "HUBSPOT_CREATE_TICKET" ? (
                                    <>
                                      <div className="grid gap-3 md:grid-cols-2">
                                        <label className="space-y-1.5 text-sm font-medium">
                                          Ticket subject
                                          <input
                                            id="automation-hubspot-subject"
                                            value={String(
                                              argumentValues.subject ?? "",
                                            )}
                                            onChange={(event) =>
                                              setArgumentValues((current) => ({
                                                ...current,
                                                subject: event.target.value,
                                              }))
                                            }
                                            className="h-10 w-full rounded-md border bg-background px-3 text-sm font-normal"
                                            placeholder="Leave blank to use the incoming ticket subject"
                                          />
                                          <span className="block text-xs font-normal text-muted-foreground">
                                            If left blank, the incoming support
                                            ticket subject is used.
                                          </span>
                                        </label>
                                        <label className="space-y-1.5 text-sm font-medium">
                                          Ticket stage
                                          <select
                                            id="automation-hubspot-stage"
                                            value={String(
                                              argumentValues.stage || "pending",
                                            )}
                                            onChange={(event) =>
                                              setArgumentValues((current) => ({
                                                ...current,
                                                stage: event.target.value,
                                              }))
                                            }
                                            className="h-10 w-full rounded-md border bg-background px-3 text-sm font-normal"
                                          >
                                            <option value="new">New</option>
                                            <option value="in progress">
                                              In progress
                                            </option>
                                            <option value="pending">
                                              Pending
                                            </option>
                                            <option value="resolved">
                                              Resolved
                                            </option>
                                            <option value="closed">
                                              Closed
                                            </option>
                                          </select>
                                        </label>
                                      </div>
                                      <label className="block space-y-1.5 text-sm font-medium">
                                        Ticket description
                                        <textarea
                                          id="automation-hubspot-description"
                                          rows={4}
                                          value={String(
                                            argumentValues.description ?? "",
                                          )}
                                          onChange={(event) =>
                                            setArgumentValues((current) => ({
                                              ...current,
                                              description: event.target.value,
                                            }))
                                          }
                                          className="w-full rounded-md border bg-background px-3 py-2 text-sm font-normal"
                                          placeholder="Leave blank to use the incoming ticket description"
                                        />
                                        <span className="block text-xs font-normal text-muted-foreground">
                                          If left blank, the incoming support
                                          ticket description is used.
                                        </span>
                                      </label>
                                      <label className="block space-y-1.5 text-sm font-medium">
                                        Pipeline
                                        <select
                                          aria-label="HubSpot pipeline"
                                          disabled
                                          value="0"
                                          className="h-10 w-full rounded-md border bg-muted px-3 text-sm font-normal text-muted-foreground"
                                        >
                                          <option value="0">
                                            Customer Support
                                          </option>
                                        </select>
                                        <span className="block text-xs font-normal text-muted-foreground">
                                          This workspace currently has the
                                          Customer Support pipeline configured.
                                        </span>
                                      </label>
                                    </>
                                  ) : (
                                    <>
                                      <label className="block space-y-1.5 text-sm font-medium">
                                        HubSpot ticket
                                        <select
                                          id="automation-hubspot-ticket"
                                          required
                                          value={String(
                                            argumentValues.hubspot_ticket_id ??
                                              "",
                                          )}
                                          onChange={(event) =>
                                            setArgumentValues((current) => ({
                                              ...current,
                                              hubspot_ticket_id:
                                                event.target.value,
                                            }))
                                          }
                                          disabled={
                                            hubspotTicketsLoading ||
                                            hubspotTickets.length === 0
                                          }
                                          className="h-10 w-full rounded-md border bg-background px-3 text-sm font-normal"
                                        >
                                          <option value="">
                                            {hubspotTicketsLoading
                                              ? "Loading HubSpot tickets…"
                                              : hubspotTickets.length
                                                ? "Select a HubSpot ticket"
                                                : "No HubSpot tickets found"}
                                          </option>
                                          {hubspotTickets.map((ticket) => (
                                            <option
                                              key={ticket.id}
                                              value={ticket.id}
                                            >
                                              {ticket.subject} · {ticket.id}
                                            </option>
                                          ))}
                                        </select>
                                        <span className="block text-xs font-normal text-muted-foreground">
                                          Tickets are loaded directly from your
                                          connected HubSpot account. This does
                                          not import or modify them.
                                        </span>
                                      </label>
                                      {toolName === "HUBSPOT_UPDATE_TICKET" ? (
                                        <>
                                          <div className="grid gap-3 md:grid-cols-2">
                                            <label className="space-y-1.5 text-sm font-medium">
                                              New subject
                                              <input
                                                id="automation-hubspot-update-subject"
                                                value={String(
                                                  argumentValues.subject ?? "",
                                                )}
                                                onChange={(event) =>
                                                  setArgumentValues(
                                                    (current) => ({
                                                      ...current,
                                                      subject:
                                                        event.target.value,
                                                    }),
                                                  )
                                                }
                                                className="h-10 w-full rounded-md border bg-background px-3 text-sm font-normal"
                                                placeholder="Leave blank to keep unchanged"
                                              />
                                            </label>
                                            <label className="space-y-1.5 text-sm font-medium">
                                              New stage
                                              <select
                                                id="automation-hubspot-update-stage"
                                                value={String(
                                                  argumentValues.stage ?? "",
                                                )}
                                                onChange={(event) =>
                                                  setArgumentValues(
                                                    (current) => ({
                                                      ...current,
                                                      stage: event.target.value,
                                                    }),
                                                  )
                                                }
                                                className="h-10 w-full rounded-md border bg-background px-3 text-sm font-normal"
                                              >
                                                <option value="">
                                                  Keep current stage
                                                </option>
                                                <option value="new">New</option>
                                                <option value="in progress">
                                                  In progress
                                                </option>
                                                <option value="pending">
                                                  Pending
                                                </option>
                                                <option value="resolved">
                                                  Resolved
                                                </option>
                                                <option value="closed">
                                                  Closed
                                                </option>
                                              </select>
                                            </label>
                                          </div>
                                          <label className="block space-y-1.5 text-sm font-medium">
                                            New description
                                            <textarea
                                              id="automation-hubspot-update-description"
                                              rows={4}
                                              value={String(
                                                argumentValues.description ??
                                                  "",
                                              )}
                                              onChange={(event) =>
                                                setArgumentValues(
                                                  (current) => ({
                                                    ...current,
                                                    description:
                                                      event.target.value,
                                                  }),
                                                )
                                              }
                                              className="w-full rounded-md border bg-background px-3 py-2 text-sm font-normal"
                                              placeholder="Leave blank to keep unchanged"
                                            />
                                          </label>
                                        </>
                                      ) : (
                                        <label className="block space-y-1.5 text-sm font-medium">
                                          Internal note
                                          <textarea
                                            id="automation-hubspot-note-body"
                                            required
                                            rows={5}
                                            value={String(
                                              argumentValues.note_body ?? "",
                                            )}
                                            onChange={(event) =>
                                              setArgumentValues((current) => ({
                                                ...current,
                                                note_body: event.target.value,
                                              }))
                                            }
                                            className="w-full rounded-md border bg-background px-3 py-2 text-sm font-normal"
                                            placeholder="Write the internal note to add to the selected HubSpot ticket"
                                          />
                                          <span className="block text-xs font-normal text-muted-foreground">
                                            This creates an internal CRM note,
                                            not a customer-facing reply. The
                                            timestamp and ticket association are
                                            generated automatically.
                                          </span>
                                        </label>
                                      )}
                                    </>
                                  )}
                                </div>
                              ) : requiredFields.length === 0 ? (
                                <p className="text-sm text-muted-foreground">
                                  This action does not require any additional
                                  input.
                                </p>
                              ) : (
                                <div className="grid gap-3 md:grid-cols-2">
                                  {requiredFields.map((field) => {
                                    const fieldType = field.schema.type;
                                    const value = getNestedValue(
                                      argumentValues,
                                      field.name,
                                    );
                                    const commonClass =
                                      "h-10 w-full rounded-md border bg-background px-3 text-sm font-normal";
                                    return (
                                      <label
                                        key={field.name}
                                        className="space-y-1.5 text-sm font-medium"
                                      >
                                        {field.label}
                                        {Array.isArray(field.schema.enum) ? (
                                          <select
                                            id={`automation-action-${field.name}`}
                                            required
                                            value={
                                              value === undefined
                                                ? ""
                                                : String(value)
                                            }
                                            onChange={(event) =>
                                              setArgumentValues((current) =>
                                                setNestedValue(
                                                  current,
                                                  field.name,
                                                  event.target.value,
                                                ),
                                              )
                                            }
                                            className={commonClass}
                                          >
                                            <option value="">
                                              Choose {field.label.toLowerCase()}
                                            </option>
                                            {field.schema.enum.map((option) => (
                                              <option
                                                key={String(option)}
                                                value={String(option)}
                                              >
                                                {String(option)}
                                              </option>
                                            ))}
                                          </select>
                                        ) : fieldType === "boolean" ? (
                                          <select
                                            id={`automation-action-${field.name}`}
                                            required
                                            value={
                                              value === undefined
                                                ? ""
                                                : String(value)
                                            }
                                            onChange={(event) =>
                                              setArgumentValues((current) =>
                                                setNestedValue(
                                                  current,
                                                  field.name,
                                                  event.target.value === "true",
                                                ),
                                              )
                                            }
                                            className={commonClass}
                                          >
                                            <option value="">
                                              Choose an option
                                            </option>
                                            <option value="true">Yes</option>
                                            <option value="false">No</option>
                                          </select>
                                        ) : fieldType === "object" ||
                                          (fieldType === "array" &&
                                            field.schema.items?.type ===
                                              "object") ? (
                                          <textarea
                                            id={`automation-action-${field.name}`}
                                            required
                                            rows={3}
                                            value={
                                              typeof value === "string"
                                                ? value
                                                : value === undefined
                                                  ? ""
                                                  : JSON.stringify(
                                                      value,
                                                      null,
                                                      2,
                                                    )
                                            }
                                            onChange={(event) => {
                                              const raw = event.target.value;
                                              try {
                                                const parsed = JSON.parse(raw);
                                                setArgumentValues((current) =>
                                                  setNestedValue(
                                                    current,
                                                    field.name,
                                                    parsed,
                                                  ),
                                                );
                                              } catch {
                                                setArgumentValues((current) =>
                                                  setNestedValue(
                                                    current,
                                                    field.name,
                                                    raw,
                                                  ),
                                                );
                                              }
                                            }}
                                            className="w-full rounded-md border bg-background px-3 py-2 font-mono text-xs font-normal"
                                            placeholder="Enter a JSON object"
                                          />
                                        ) : (
                                          <input
                                            id={`automation-action-${field.name}`}
                                            required
                                            type={
                                              fieldType === "integer" ||
                                              fieldType === "number"
                                                ? "number"
                                                : field.schema.format ===
                                                    "email"
                                                  ? "email"
                                                  : "text"
                                            }
                                            value={
                                              value === undefined
                                                ? ""
                                                : String(value)
                                            }
                                            onChange={(event) => {
                                              const raw = event.target.value;
                                              const nextValue =
                                                fieldType === "integer"
                                                  ? raw === ""
                                                    ? ""
                                                    : Number.parseInt(raw, 10)
                                                  : fieldType === "number"
                                                    ? raw === ""
                                                      ? ""
                                                      : Number(raw)
                                                    : fieldType === "array" &&
                                                        field.schema.items
                                                          ?.type !== "object"
                                                      ? raw
                                                          .split(",")
                                                          .map((item) =>
                                                            item.trim(),
                                                          )
                                                          .filter(Boolean)
                                                          .map((item) =>
                                                            field.schema.items
                                                              ?.type ===
                                                            "integer"
                                                              ? Number.parseInt(
                                                                  item,
                                                                  10,
                                                                )
                                                              : field.schema
                                                                    .items
                                                                    ?.type ===
                                                                  "number"
                                                                ? Number(item)
                                                                : item,
                                                          )
                                                      : raw;
                                              setArgumentValues((current) =>
                                                setNestedValue(
                                                  current,
                                                  field.name,
                                                  nextValue,
                                                ),
                                              );
                                            }}
                                            className={commonClass}
                                            placeholder={
                                              fieldType === "array"
                                                ? "Enter values separated by commas"
                                                : field.schema.description ||
                                                  `Enter ${field.label.toLowerCase()}`
                                            }
                                          />
                                        )}
                                        {field.description && (
                                          <span className="block text-xs font-normal text-muted-foreground">
                                            {field.description}
                                          </span>
                                        )}
                                      </label>
                                    );
                                  })}
                                </div>
                              )}
                              {isHubSpotAction ? (
                                <p className="text-xs text-muted-foreground">
                                  HubSpot-specific fields are prepared securely
                                  by the backend. No technical placeholders or
                                  raw JSON are required.
                                </p>
                              ) : (
                                <p className="text-xs text-muted-foreground">
                                  Only required fields are shown. Ticket
                                  placeholders are supported for text inputs.
                                </p>
                              )}
                            </section>
                          );
                        })()}
                      <div className="md:col-span-2 space-y-3 rounded-lg border p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold">
                              Run only when these conditions match
                            </p>
                            <p className="text-xs text-muted-foreground">
                              Leave empty to run for every matching trigger.
                            </p>
                          </div>
                          <div className="flex gap-2">
                            <select
                              aria-label="Condition logic"
                              value={conditions.logic}
                              onChange={(event) =>
                                setConditions((current) => ({
                                  ...current,
                                  logic: event.target.value as "all" | "any",
                                }))
                              }
                              className="h-9 rounded-md border bg-background px-2 text-sm"
                            >
                              <option value="all">Match all</option>
                              <option value="any">Match any</option>
                            </select>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={addCondition}
                            >
                              Add condition
                            </Button>
                          </div>
                        </div>
                        {conditions.rules.map((condition, index) => (
                          <div
                            key={index}
                            className="grid gap-2 sm:grid-cols-[1fr_1fr_1fr_auto]"
                          >
                            <select
                              aria-label="Condition field"
                              value={condition.field}
                              onChange={(event) =>
                                updateCondition(index, {
                                  field: event.target
                                    .value as AutomationConditionRule["field"],
                                })
                              }
                              className="h-9 rounded-md border bg-background px-2 text-sm"
                            >
                              <option value="category">Category</option>
                              <option value="priority">Priority</option>
                              <option value="status">Status</option>
                              <option value="source">Source</option>
                            </select>
                            <select
                              aria-label="Condition operator"
                              value={condition.operator}
                              onChange={(event) =>
                                updateCondition(index, {
                                  operator: event.target
                                    .value as AutomationConditionRule["operator"],
                                })
                              }
                              className="h-9 rounded-md border bg-background px-2 text-sm"
                            >
                              <option value="equals">Equals</option>
                              <option value="not_equals">Does not equal</option>
                              <option value="contains">Contains</option>
                              <option value="not_contains">
                                Does not contain
                              </option>
                              <option value="is_empty">Is empty</option>
                              <option value="is_not_empty">Is not empty</option>
                            </select>
                            {condition.operator !== "is_empty" &&
                            condition.operator !== "is_not_empty" ? (
                              <input
                                aria-label="Condition value"
                                value={condition.value ?? ""}
                                onChange={(event) =>
                                  updateCondition(index, {
                                    value: event.target.value,
                                  })
                                }
                                placeholder="Value (e.g. urgent)"
                                className="h-9 rounded-md border bg-background px-3 text-sm"
                              />
                            ) : (
                              <div className="flex items-center text-xs text-muted-foreground">
                                No value required
                              </div>
                            )}
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() =>
                                setConditions((current) => ({
                                  ...current,
                                  rules: current.rules.filter(
                                    (_, i) => i !== index,
                                  ),
                                }))
                              }
                            >
                              Remove
                            </Button>
                          </div>
                        ))}
                      </div>
                      {channels.length > 0 && (
                        <label className="space-y-1.5 text-sm font-medium md:col-span-2">
                          Destination channel
                          <select
                            onChange={(event) => {
                              if (event.target.value) {
                                const channel = channels.find(
                                  (item) => item.id === event.target.value,
                                );
                                if (channel) {
                                  setArgumentValues((current) => ({
                                    ...current,
                                    channel: channel.id,
                                  }));
                                }
                              }
                            }}
                            className="h-10 w-full rounded-md border bg-background px-3 font-normal"
                          >
                            <option value="">
                              {channelsLoading
                                ? "Loading channels…"
                                : "Choose a channel"}
                            </option>
                            {channels.map((channel) => (
                              <option key={channel.id} value={channel.id}>
                                #{channel.name}
                              </option>
                            ))}
                          </select>
                        </label>
                      )}
                    </div>
                    {ruleError && (
                      <p role="alert" className="mt-3 text-sm text-destructive">
                        {ruleError}
                      </p>
                    )}
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                      <p className="text-xs text-muted-foreground">
                        Only connected general-purpose integrations are
                        available. Support inbox connections remain read-only.
                      </p>
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => setShowRuleForm(false)}
                        >
                          Cancel
                        </Button>
                        <Button
                          type="submit"
                          disabled={
                            savingRule ||
                            connections.length === 0 ||
                            loadingActions
                          }
                        >
                          {savingRule ? "Creating…" : "Create rule"}
                        </Button>
                      </div>
                    </div>
                    {connections.length === 0 && (
                      <p className="mt-2 text-xs text-amber-700">
                        Connect a general-purpose integration on the Connections
                        page first.
                      </p>
                    )}
                  </form>
                </div>
              </DialogContent>
            </Dialog>

            {activityError && (
              <div className="mb-3">
                <ErrorState
                  message={activityError}
                  onRetry={() => void loadManagementData()}
                />
              </div>
            )}
            {ruleError && !showRuleForm && (
              <p role="alert" className="mb-3 text-sm text-destructive">
                {ruleError}
              </p>
            )}
            {activityLoading ? (
              <p className="py-6 text-center text-sm text-muted-foreground">
                Loading automation rules…
              </p>
            ) : rules.length === 0 ? (
              <EmptyState
                title="No automation rules yet"
                description="Create your first rule to connect ticket events to actions in your connected tools."
                action={
                  <Button size="sm" onClick={() => setShowRuleForm(true)}>
                    <Plus className="mr-2 h-4 w-4" />
                    Create your first rule
                  </Button>
                }
              />
            ) : (
              <AutomationRulesList
                rules={rules}
                busyRuleId={ruleBusyId}
                onToggle={(rule, enabled) => void updateRule(rule, enabled)}
                onDelete={(rule) => void deleteRule(rule)}
                onUpdate={async (rule, payload) => {
                  setRuleBusyId(rule.id);
                  setRuleError(null);
                  try {
                    await automationRulesApi.update(rule.id, payload);
                    await loadManagementData();
                  } catch (error) {
                    const message =
                      error instanceof Error
                        ? error.message
                        : "Unable to update automation rule.";
                    setRuleError(message);
                    throw new Error(message);
                  } finally {
                    setRuleBusyId(null);
                  }
                }}
              />
            )}
          </Panel>

          <Panel
            title="Automation activity"
            description="A record of actions triggered by your rules, including actions waiting for approval."
          >
            {activityLoading ? (
              <p className="py-5 text-sm text-muted-foreground">
                Loading activity…
              </p>
            ) : executions.length === 0 ? (
              <EmptyState
                title="No automation activity yet"
                description="When a ticket matches an enabled rule, its action will appear here."
              />
            ) : (
              <>
                {decisionError && (
                  <p
                    role="alert"
                    className="mb-3 rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive"
                  >
                    {decisionError}
                  </p>
                )}
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[760px] text-left text-sm">
                    <thead>
                      <tr className="border-b text-xs text-muted-foreground">
                        <th className="px-3 py-3 font-medium">Action / rule</th>
                        <th className="px-3 py-3 font-medium">Trigger</th>
                        <th className="px-3 py-3 font-medium">Status</th>
                        <th className="px-3 py-3 font-medium">Time</th>
                        <th className="px-3 py-3 font-medium">Decision</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {executions.map((execution) => {
                        const status = getStatus(execution.status);
                        return (
                          <tr key={execution.id}>
                            <td className="px-3 py-3">
                              <p className="font-medium">
                                {execution.rule_name || "Automation"}
                              </p>
                              <p className="mt-0.5 max-w-[360px] truncate text-xs text-muted-foreground">
                                {execution.ticket_subject ||
                                  execution.ticket_id}
                              </p>
                              {execution.detail && (
                                <p className="mt-1 max-w-[420px] text-xs text-muted-foreground">
                                  {execution.detail}
                                </p>
                              )}
                              {execution.status === "failed" &&
                                execution.error && (
                                  <p className="mt-1 max-w-[420px] text-xs text-destructive">
                                    {execution.error}
                                  </p>
                                )}
                              {execution.status === "failed" &&
                                execution.attempt_count != null &&
                                execution.attempt_count > 0 && (
                                  <p className="mt-1 text-xs text-muted-foreground">
                                    Total attempts: {execution.attempt_count}
                                  </p>
                                )}
                              {execution.status === "failed" &&
                                execution.failure_type === "permanent" && (
                                  <p className="mt-1 max-w-[420px] text-xs text-amber-700 dark:text-amber-400">
                                    Fix the rule or action configuration, then
                                    trigger a new execution. Retrying this
                                    unchanged payload will fail again.
                                  </p>
                                )}
                              {execution.status === "failed" &&
                                execution.failure_type === "ambiguous" && (
                                  <p className="mt-1 max-w-[420px] text-xs text-amber-700 dark:text-amber-400">
                                    Delivery could not be confirmed. Check the
                                    connected service before attempting another
                                    send.
                                  </p>
                                )}
                            </td>
                            <td className="px-3 py-3 text-muted-foreground">
                              {(execution.trigger_event || "").replaceAll(
                                "_",
                                " ",
                              )}
                            </td>
                            <td className="px-3 py-3">
                              <Badge className={status.badgeClass}>
                                {status.label}
                              </Badge>
                              {execution.pending_action_id && (
                                <p className="mt-1 text-xs text-amber-700">
                                  Approval required
                                </p>
                              )}
                            </td>
                            <td className="whitespace-nowrap px-3 py-3 text-xs text-muted-foreground">
                              {dateTime(execution.created_at)}
                            </td>
                            <td className="px-3 py-3">
                              {execution.status === "pending_approval" ? (
                                <div className="flex items-center gap-2">
                                  <Button
                                    size="sm"
                                    disabled={decisionBusyId === execution.id}
                                    onClick={() =>
                                      void decideExecution(execution, "approve")
                                    }
                                  >
                                    <CheckCircle2 className="mr-1 h-3.5 w-3.5" />{" "}
                                    Approve
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    disabled={decisionBusyId === execution.id}
                                    onClick={() =>
                                      void decideExecution(execution, "deny")
                                    }
                                  >
                                    <XCircle className="mr-1 h-3.5 w-3.5" />{" "}
                                    Deny
                                  </Button>
                                </div>
                              ) : execution.status === "awaiting_review" &&
                                execution.pending_action_id ? (
                                <span className="text-xs text-muted-foreground">
                                  Review in ticket
                                </span>
                              ) : execution.status === "failed" &&
                                execution.retryable === true ? (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={retryBusyId === execution.id}
                                  onClick={() => void retryExecution(execution)}
                                >
                                  <RefreshCw
                                    className={cn(
                                      "mr-1 h-3.5 w-3.5",
                                      retryBusyId === execution.id &&
                                        "animate-spin",
                                    )}
                                  />
                                  {retryBusyId === execution.id
                                    ? "Queuing…"
                                    : "Retry"}
                                </Button>
                              ) : execution.status === "failed" &&
                                execution.failure_type === "permanent" ? (
                                <span className="text-xs font-medium text-amber-700 dark:text-amber-400">
                                  Fix configuration
                                </span>
                              ) : execution.status === "failed" &&
                                execution.failure_type === "ambiguous" ? (
                                <span className="text-xs font-medium text-amber-700 dark:text-amber-400">
                                  Verify delivery
                                </span>
                              ) : (
                                <span
                                  className={cn(
                                    "text-xs font-medium",
                                    execution.decision === "approved" &&
                                      "text-emerald-700 dark:text-emerald-400",
                                    execution.decision === "denied" &&
                                      "text-muted-foreground",
                                    execution.decision === "automatic" &&
                                      "text-blue-700 dark:text-blue-400",
                                    execution.decision === "pending" &&
                                      "text-amber-700 dark:text-amber-400",
                                  )}
                                >
                                  {execution.decision === "approved"
                                    ? "Approved"
                                    : execution.decision === "denied"
                                      ? "Denied"
                                      : execution.decision === "automatic"
                                        ? "Automatic"
                                        : execution.decision === "pending"
                                          ? "Pending"
                                          : "—"}
                                </span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </Panel>
        </div>
      ) : (
        <div
          role="tabpanel"
          id="automation-workflows-panel"
          aria-labelledby="automation-workflows-tab"
          className="space-y-6"
        >
          <Panel
            title="Ticket workflow"
            description="The stages a ticket moves through during AI-assisted support resolution."
          >
            <ol className="flex flex-wrap items-center gap-2">
              {stageOrder.map(([key, label], index) => (
                <li key={key} className="flex items-center gap-2">
                  <span className="rounded-lg border bg-muted/30 px-3 py-2 text-sm font-medium">
                    {label}
                  </span>
                  {index < stageOrder.length - 1 && (
                    <ArrowRight className="h-4 w-4 text-muted-foreground" />
                  )}
                </li>
              ))}
            </ol>
          </Panel>

          <Panel
            title="Workflow runs"
            description="Inspect the processing history for individual support tickets."
            action={
              <span className="text-xs text-muted-foreground">
                {totalRuns} runs
              </span>
            }
            bodyClassName="p-3 sm:p-5"
          >
            {runsLoading ? (
              <p className="p-5 text-sm text-muted-foreground">
                Loading workflow runs…
              </p>
            ) : runsError ? (
              <ErrorState message={runsError} onRetry={() => void loadRuns()} />
            ) : runs.length === 0 ? (
              <EmptyState
                title="No workflow runs yet"
                description="Runs will appear here when support tickets enter the resolution workflow."
              />
            ) : (
              <ul className="space-y-2">
                {runs.map((run) => {
                  const expanded = expandedRun === run.id;
                  const status = getStatus(getRunStatus(run));
                  const Icon = status.icon;
                  const stages: WorkflowStage[] = stageOrder.map(
                    ([key, label]) =>
                      run.stages.find((stage) => stage.key === key) ?? {
                        key,
                        label,
                        status: "pending",
                        description: "Stage data has not been recorded.",
                      },
                  );
                  return (
                    <li
                      key={run.id}
                      className="overflow-hidden rounded-xl border"
                    >
                      <button
                        type="button"
                        className="flex w-full items-center gap-3 p-4 text-left hover:bg-muted/30"
                        aria-expanded={expanded}
                        onClick={() => setExpandedRun(expanded ? null : run.id)}
                      >
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-medium">
                            {(run.ticket_id || run.id).slice(0, 8)} ·{" "}
                            {run.ticket_subject || "Untitled ticket"}
                          </p>
                          <p className="mt-1 text-xs text-muted-foreground">
                            Run {run.id.slice(0, 8)} ·{" "}
                            {dateTime(run.started_at || run.created_at)}
                          </p>
                        </div>
                        <div className="hidden items-center gap-1 md:flex">
                          {stages.map((stage) => {
                            const stageStatus = getStatus(stage.status);
                            const StageIcon = stageStatus.icon;
                            return (
                              <StageIcon
                                key={stage.key}
                                className={cn("h-4 w-4", stageStatus.iconClass)}
                                aria-label={`${stage.label}: ${stageStatus.label}`}
                              />
                            );
                          })}
                        </div>
                        <Badge className={status.badgeClass}>
                          <Icon className="mr-1 h-3 w-3" />
                          {status.label}
                        </Badge>
                        <ChevronDown
                          className={cn(
                            "h-4 w-4 shrink-0 text-muted-foreground transition-transform",
                            expanded && "rotate-180",
                          )}
                        />
                      </button>
                      {expanded && (
                        <div className="border-t bg-muted/10 px-4 py-4">
                          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                            <span>
                              {run.source || "Unknown source"} ·{" "}
                              {run.priority || "—"} ·{" "}
                              {run.category || "Uncategorized"}
                            </span>
                            <Link
                              className="font-medium text-primary hover:underline"
                              href={`/inbox/${encodeURIComponent(run.ticket_id)}`}
                            >
                              Open ticket{" "}
                              <ArrowRight className="inline h-3 w-3" />
                            </Link>
                          </div>
                          <ol className="space-y-4">
                            {stages.map((stage) => {
                              const stageStatus = getStatus(stage.status);
                              const StageIcon = stageStatus.icon;
                              return (
                                <li key={stage.key} className="flex gap-3">
                                  <StageIcon
                                    className={cn(
                                      "mt-0.5 h-5 w-5 shrink-0",
                                      stageStatus.iconClass,
                                    )}
                                  />
                                  <div className="min-w-0 flex-1">
                                    <div className="flex flex-wrap items-center gap-2">
                                      <p className="text-sm font-medium">
                                        {stage.label}
                                      </p>
                                      <Badge className={stageStatus.badgeClass}>
                                        {stageStatus.label}
                                      </Badge>
                                      <span className="ml-auto text-xs text-muted-foreground">
                                        {dateTime(
                                          stage.completed_at ||
                                            stage.started_at,
                                        )}
                                      </span>
                                    </div>
                                    {stage.description && (
                                      <p className="mt-1 text-sm text-muted-foreground">
                                        {stage.description}
                                      </p>
                                    )}
                                  </div>
                                </li>
                              );
                            })}
                          </ol>
                          {run.error_message && (
                            <p className="mt-4 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                              {run.error_message}
                            </p>
                          )}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
            <div className="mt-4 flex justify-end border-t pt-3">
              <Button
                variant="outline"
                size="sm"
                onClick={() => void loadRuns()}
                disabled={runsLoading}
              >
                <RefreshCw className="mr-2 h-4 w-4" />
                Refresh runs
              </Button>
            </div>
          </Panel>
        </div>
      )}
    </div>
  );
}
