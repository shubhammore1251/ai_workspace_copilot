"use client";

import { useMemo, useState, type ChangeEvent } from "react";
import { Eye, Pencil, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import type {
  AutomationConditionRule,
  AutomationConditions,
  AutomationExecutionMode,
  AutomationRule,
} from "@/lib/api/services/automations";

type UpdatePayload = Partial<
  Pick<AutomationRule, "name" | "conditions" | "execution_mode">
>;

interface AutomationRulesListProps {
  rules: AutomationRule[];
  busyRuleId: string | null;
  onToggle: (rule: AutomationRule, enabled: boolean) => void;
  onDelete: (rule: AutomationRule) => void;
  onUpdate: (rule: AutomationRule, payload: UpdatePayload) => Promise<void>;
}

const fieldLabels: Record<string, string> = {
  category: "Category",
  priority: "Priority",
  status: "Status",
  source: "Source",
};

const triggerLabels: Record<string, string> = {
  ticket_created: "A ticket is created",
  ticket_urgent: "A ticket is marked urgent",
  ticket_escalated: "A ticket is escalated",
  ticket_resolved: "A ticket is resolved",
};

function actionLabel(rule: AutomationRule) {
  const labels: Record<string, string> = {
    SLACK_CHAT_POST_MESSAGE: "Send Slack message",
    HUBSPOT_CREATE_TICKET: "Create HubSpot ticket",
    HUBSPOT_UPDATE_TICKET: "Update HubSpot ticket",
    HUBSPOT_CREATE_NOTE: "Add internal ticket note",
    GMAIL_SEND_EMAIL: "Send email",
    GMAIL_CREATE_DRAFT: "Create email draft",
  };
  return (
    labels[rule.tool_name.toUpperCase()] ??
    rule.tool_name
      .replace(/^[A-Z0-9]+_/, "")
      .replaceAll("_", " ")
      .toLowerCase()
  );
}

function readableValue(value: unknown): string {
  if (value === null || value === undefined || value === "")
    return "Not configured";
  if (typeof value === "boolean" || typeof value === "number")
    return String(value);
  if (Array.isArray(value)) return value.map(readableValue).join(", ");
  if (typeof value === "object") {
    return Object.entries(value as Record<string, unknown>)
      .map(
        ([key, item]) => `${key.replaceAll("_", " ")}: ${readableValue(item)}`,
      )
      .join(" · ");
  }
  return String(value);
}

export function AutomationRulesList({
  rules,
  busyRuleId,
  onToggle,
  onDelete,
  onUpdate,
}: AutomationRulesListProps) {
  const [viewRule, setViewRule] = useState<AutomationRule | null>(null);
  const [editRule, setEditRule] = useState<AutomationRule | null>(null);
  const [deleteRule, setDeleteRule] = useState<AutomationRule | null>(null);
  const [editName, setEditName] = useState("");
  const [editMode, setEditMode] = useState<AutomationExecutionMode>("approval");
  const [editConditions, setEditConditions] = useState<AutomationConditions>({
    logic: "all",
    rules: [],
  });
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const openEdit = (rule: AutomationRule) => {
    setEditRule(rule);
    setEditName(rule.name);
    setEditMode(rule.execution_mode);
    setEditConditions(rule.conditions ?? { logic: "all", rules: [] });
    setEditError(null);
  };

  const saveEdit = async () => {
    if (!editRule) return;
    if (editName.trim().length < 2) {
      setEditError("Rule name must contain at least 2 characters.");
      return;
    }
    setSaving(true);
    setEditError(null);
    try {
      await onUpdate(editRule, {
        name: editName.trim(),
        execution_mode: editMode,
        conditions: editConditions,
      });
      setEditRule(null);
    } catch (error) {
      setEditError(
        error instanceof Error ? error.message : "Unable to update rule.",
      );
    } finally {
      setSaving(false);
    }
  };

  const updateCondition = (
    index: number,
    patch: Partial<AutomationConditionRule>,
  ) => {
    setEditConditions((current) => ({
      ...current,
      rules: current.rules.map((condition, position) =>
        position === index ? { ...condition, ...patch } : condition,
      ),
    }));
  };

  const addCondition = () => {
    setEditConditions((current) => ({
      ...current,
      rules: [
        ...current.rules,
        { field: "priority", operator: "equals", value: "" },
      ],
    }));
  };

  const selectedRuleDetails = useMemo(() => {
    if (!viewRule) return [];
    return Object.entries(viewRule.arguments_template ?? {}).map(
      ([key, value]) => ({
        label: key
          .replaceAll("_", " ")
          .replace(/\b\w/g, (letter) => letter.toUpperCase()),
        value: readableValue(value),
      }),
    );
  }, [viewRule]);

  const handleViewRule = (rule: AutomationRule) => () => setViewRule(rule);
  const handleEditRule = (rule: AutomationRule) => () => openEdit(rule);
  const handleToggleRule = (rule: AutomationRule) => () =>
    onToggle(rule, !rule.is_enabled);
  const handleRequestDelete = (rule: AutomationRule) => () =>
    setDeleteRule(rule);
  const handleViewDialogOpenChange = (open: boolean) => {
    if (!open) setViewRule(null);
  };
  const handleEditDialogOpenChange = (open: boolean) => {
    if (!open) setEditRule(null);
  };
  const handleDeleteDialogOpenChange = (open: boolean) => {
    if (!open) setDeleteRule(null);
  };
  const handleCloseViewDialog = () => setViewRule(null);
  const handleEditFromView = () => {
    if (!viewRule) return;
    const rule = viewRule;
    setViewRule(null);
    openEdit(rule);
  };
  const handleEditNameChange = (event: ChangeEvent<HTMLInputElement>) =>
    setEditName(event.target.value);
  const handleEditModeChange = (event: ChangeEvent<HTMLSelectElement>) =>
    setEditMode(event.target.value as AutomationExecutionMode);
  const handleEditLogicChange = (event: ChangeEvent<HTMLSelectElement>) => {
    setEditConditions((current) => ({
      ...current,
      logic: event.target.value as "all" | "any",
    }));
  };
  const handleConditionFieldChange =
    (index: number) => (event: ChangeEvent<HTMLSelectElement>) =>
      updateCondition(index, {
        field: event.target.value as AutomationConditionRule["field"],
      });
  const handleConditionOperatorChange =
    (index: number) => (event: ChangeEvent<HTMLSelectElement>) =>
      updateCondition(index, {
        operator: event.target.value as AutomationConditionRule["operator"],
      });
  const handleConditionValueChange =
    (index: number) => (event: ChangeEvent<HTMLInputElement>) =>
      updateCondition(index, { value: event.target.value });
  const handleRemoveCondition = (index: number) => () => {
    setEditConditions((current) => ({
      ...current,
      rules: current.rules.filter((_, position) => position !== index),
    }));
  };
  const handleCancelEdit = () => setEditRule(null);
  const handleSaveEdit = () => void saveEdit();
  const handleCancelDelete = () => setDeleteRule(null);
  const handleConfirmDelete = () => {
    if (deleteRule) onDelete(deleteRule);
    setDeleteRule(null);
  };

  return (
    <>
      <div className="divide-y rounded-lg border">
        {rules.map((rule) => (
          <div
            key={rule.id}
            className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center"
          >
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-medium">{rule.name}</p>
                <span
                  className={`rounded-full border px-2 py-0.5 text-xs ${
                    rule.is_enabled
                      ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                      : "border-border bg-muted text-muted-foreground"
                  }`}
                >
                  {rule.is_enabled ? "Enabled" : "Disabled"}
                </span>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                {triggerLabels[rule.trigger_event] ??
                  rule.trigger_event.replaceAll("_", " ")}
                <span className="px-1">·</span>
                {rule.provider}
                <span className="px-1">·</span>
                {actionLabel(rule)}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {rule.execution_mode === "approval"
                  ? "Requires approval"
                  : "Runs automatically"}
                <span className="px-1">·</span>
                {(rule.conditions?.rules ?? []).length
                  ? `${rule.conditions.rules.length} condition${rule.conditions.rules.length === 1 ? "" : "s"}`
                  : "No conditions"}
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={handleViewRule(rule)}
              >
                <Eye className="mr-1.5 h-4 w-4" /> View
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={handleEditRule(rule)}
              >
                <Pencil className="mr-1.5 h-4 w-4" /> Edit
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={busyRuleId === rule.id}
                onClick={handleToggleRule(rule)}
              >
                {rule.is_enabled ? "Disable" : "Enable"}
              </Button>
              <Button
                size="icon"
                variant="ghost"
                className="text-destructive hover:text-destructive"
                aria-label={`Delete ${rule.name}`}
                disabled={busyRuleId === rule.id}
                onClick={handleRequestDelete(rule)}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          </div>
        ))}
      </div>

      <Dialog
        open={Boolean(viewRule)}
        onOpenChange={handleViewDialogOpenChange}
      >
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{viewRule?.name ?? "Automation rule"}</DialogTitle>
            <DialogDescription>
              Review when this rule runs, which integration it uses and what
              action it performs.
            </DialogDescription>
          </DialogHeader>
          {viewRule && (
            <div className="space-y-5">
              <section className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg border p-3">
                  <p className="text-xs text-muted-foreground">Status</p>
                  <p className="mt-1 font-medium">
                    {viewRule.is_enabled ? "Enabled" : "Disabled"}
                  </p>
                </div>
                <div className="rounded-lg border p-3">
                  <p className="text-xs text-muted-foreground">
                    Execution mode
                  </p>
                  <p className="mt-1 font-medium">
                    {viewRule.execution_mode === "approval"
                      ? "Requires approval"
                      : "Automatic"}
                  </p>
                </div>
                <div className="rounded-lg border p-3">
                  <p className="text-xs text-muted-foreground">Trigger</p>
                  <p className="mt-1 font-medium">
                    {triggerLabels[viewRule.trigger_event] ??
                      viewRule.trigger_event}
                  </p>
                </div>
                <div className="rounded-lg border p-3">
                  <p className="text-xs text-muted-foreground">
                    Integration / action
                  </p>
                  <p className="mt-1 font-medium">
                    {viewRule.provider} · {actionLabel(viewRule)}
                  </p>
                </div>
              </section>
              <section className="space-y-2">
                <h3 className="text-sm font-semibold">Conditions</h3>
                <p className="text-xs text-muted-foreground">
                  Match {viewRule.conditions?.logic === "any" ? "any" : "all"}{" "}
                  of the following conditions.
                </p>
                {(viewRule.conditions?.rules ?? []).length ? (
                  <div className="space-y-2">
                    {viewRule.conditions.rules.map((condition, index) => (
                      <div
                        key={`${condition.field}-${index}`}
                        className="rounded-md bg-muted/40 px-3 py-2 text-sm"
                      >
                        <strong>
                          {fieldLabels[condition.field] ?? condition.field}
                        </strong>{" "}
                        {condition.operator.replaceAll("_", " ")}{" "}
                        {condition.value ? (
                          <strong>{condition.value}</strong>
                        ) : (
                          ""
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    Runs for every ticket matching the trigger.
                  </p>
                )}
              </section>
              <section className="space-y-2">
                <h3 className="text-sm font-semibold">Action configuration</h3>
                {selectedRuleDetails.length ? (
                  <dl className="divide-y rounded-lg border">
                    {selectedRuleDetails.map((item) => (
                      <div
                        key={item.label}
                        className="grid gap-1 px-3 py-2 sm:grid-cols-[150px_1fr]"
                      >
                        <dt className="text-xs font-medium text-muted-foreground">
                          {item.label}
                        </dt>
                        <dd className="break-words text-sm">{item.value}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    No additional action settings.
                  </p>
                )}
              </section>
              <p className="text-xs text-muted-foreground">
                Created {new Date(viewRule.created_at).toLocaleString()} ·
                Updated {new Date(viewRule.updated_at).toLocaleString()}
              </p>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={handleCloseViewDialog}>
              Close
            </Button>
            {viewRule && (
              <Button onClick={handleEditFromView}>Edit rule</Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={Boolean(editRule)}
        onOpenChange={handleEditDialogOpenChange}
      >
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>Edit automation rule</DialogTitle>
            <DialogDescription>
              Update the rule name, execution mode and matching conditions. Its
              integration and action remain unchanged.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <label className="block space-y-1.5 text-sm font-medium">
              Rule name
              <input
                value={editName}
                onChange={handleEditNameChange}
                maxLength={120}
                className="h-10 w-full rounded-md border bg-background px-3 font-normal"
              />
            </label>
            <label className="block space-y-1.5 text-sm font-medium">
              Execution mode
              <select
                value={editMode}
                onChange={handleEditModeChange}
                className="h-10 w-full rounded-md border bg-background px-3 font-normal"
              >
                <option value="approval">Require approval</option>
                <option value="auto">Run automatically</option>
              </select>
            </label>
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold">Conditions</h3>
                  <p className="text-xs text-muted-foreground">
                    Leave empty to run for every matching trigger.
                  </p>
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={addCondition}
                >
                  Add condition
                </Button>
              </div>
              <label className="flex items-center gap-2 text-sm">
                <span className="text-muted-foreground">Match</span>
                <select
                  value={editConditions.logic}
                  onChange={handleEditLogicChange}
                  className="h-9 rounded-md border bg-background px-2"
                >
                  <option value="all">All conditions</option>
                  <option value="any">Any condition</option>
                </select>
              </label>
              {editConditions.rules.map((condition, index) => (
                <div
                  key={index}
                  className="grid gap-2 sm:grid-cols-[1fr_1fr_1fr_auto]"
                >
                  <select
                    aria-label="Condition field"
                    value={condition.field}
                    onChange={handleConditionFieldChange(index)}
                    className="h-9 min-w-0 rounded-md border bg-background px-2 text-sm"
                  >
                    <option value="category">Category</option>
                    <option value="priority">Priority</option>
                    <option value="status">Status</option>
                    <option value="source">Source</option>
                  </select>
                  <select
                    aria-label="Condition operator"
                    value={condition.operator}
                    onChange={handleConditionOperatorChange(index)}
                    className="h-9 min-w-0 rounded-md border bg-background px-2 text-sm"
                  >
                    <option value="equals">Equals</option>
                    <option value="not_equals">Does not equal</option>
                    <option value="contains">Contains</option>
                    <option value="not_contains">Does not contain</option>
                    <option value="is_empty">Is empty</option>
                    <option value="is_not_empty">Is not empty</option>
                  </select>
                  <input
                    aria-label="Condition value"
                    value={condition.value ?? ""}
                    disabled={
                      condition.operator === "is_empty" ||
                      condition.operator === "is_not_empty"
                    }
                    onChange={handleConditionValueChange(index)}
                    placeholder="Value"
                    className="h-9 min-w-0 rounded-md border bg-background px-2 text-sm"
                  />
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={handleRemoveCondition(index)}
                  >
                    Remove
                  </Button>
                </div>
              ))}
            </section>
            {editError && (
              <p role="alert" className="text-sm text-destructive">
                {editError}
              </p>
            )}
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={handleCancelEdit}
              disabled={saving}
            >
              Cancel
            </Button>
            <Button onClick={handleSaveEdit} disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={Boolean(deleteRule)}
        onOpenChange={handleDeleteDialogOpenChange}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete automation rule?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently deletes “{deleteRule?.name}”. Existing execution
              history will remain available.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={handleCancelDelete}>
              Cancel
            </AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={handleConfirmDelete}
            >
              Delete rule
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
