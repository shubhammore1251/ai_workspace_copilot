"use client";

import type { ChangeEvent } from "react";
import { Loader2, Pencil, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  approvalEntries,
  approvalFieldLabel,
  approvalValue,
  friendlyActionLabel,
} from "@/components/tickets/ticket-chat-utils";
import type { PendingAction } from "@/lib/api/services/pending-actions";

type Props = {
  action: PendingAction;
  actionBusy: boolean;
  isEditing: boolean;
  editedArguments: Record<string, string>;
  onEditedArgumentChange: (key: string, value: string) => void;
  onCancelEdit: () => void;
  onSaveEdit: () => void;
  aiRevisionOpen: boolean;
  aiRevisionInstruction: string;
  onAiRevisionInstructionChange: (value: string) => void;
  revisionAiBusy: boolean;
  onCancelAiRevision: () => void;
  onGenerateAiRevision: () => void;
  onEdit: () => void;
  onRetryWithAI: () => void;
  onApprove: () => void;
  onDeny: () => void;
  previewIssue: string | null;
};

/** Presents a pending tool action and delegates all mutations to its owner. */
export function TicketPendingApprovalCard({
  action,
  actionBusy,
  isEditing,
  editedArguments,
  onEditedArgumentChange,
  onCancelEdit,
  onSaveEdit,
  aiRevisionOpen,
  aiRevisionInstruction,
  onAiRevisionInstructionChange,
  revisionAiBusy,
  onCancelAiRevision,
  onGenerateAiRevision,
  onEdit,
  onRetryWithAI,
  onApprove,
  onDeny,
  previewIssue,
}: Props) {
  const hasArguments = Object.keys(action.arguments || {}).length > 0;
  const handleArgumentChange =
    (key: string) => (event: ChangeEvent<HTMLTextAreaElement>) =>
      onEditedArgumentChange(key, event.target.value);

  const handleAiRevisionInstructionChange = (
    event: ChangeEvent<HTMLTextAreaElement>,
  ) => {
    onAiRevisionInstructionChange(event.target.value);
  };

  return (
    <div className="mt-3 rounded-xl border bg-background p-3 text-foreground shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs font-semibold">Approval required</p>
        <span className="rounded-full bg-amber-500/10 px-2 py-1 text-[10px] font-medium text-amber-700 dark:text-amber-300">
          Pending
        </span>
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        {friendlyActionLabel(action.tool_name)}
      </p>

      <div className="mt-3 rounded-lg border bg-muted/30 p-3">
        <p className="mb-2 text-xs font-semibold">
          Review exactly what will be sent or changed
        </p>
        {isEditing ? (
          <div className="space-y-3">
            {approvalEntries(action.arguments || {}).map(([key]) => (
              <div key={key} className="min-w-0">
                <label className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                  {approvalFieldLabel(key)}
                </label>
                <Textarea
                  value={editedArguments[key] ?? ""}
                  onChange={handleArgumentChange(key)}
                  rows={
                    [
                      "body",
                      "text",
                      "message",
                      "content",
                      "hs_note_body",
                    ].includes(key)
                      ? 6
                      : 2
                  }
                  className="mt-1 min-h-0 resize-y bg-background text-sm"
                />
              </div>
            ))}
            <div className="flex justify-end gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={actionBusy}
                onClick={onCancelEdit}
              >
                Cancel
              </Button>
              <Button size="sm" disabled={actionBusy} onClick={onSaveEdit}>
                {actionBusy && (
                  <Loader2 className="mr-1 h-3.5 w-3.5 animate-spin" />
                )}
                Save changes
              </Button>
            </div>
          </div>
        ) : (
          <dl className="space-y-3">
            {approvalEntries(action.arguments || {}).map(([key, value]) => (
              <div key={key} className="min-w-0">
                <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                  {approvalFieldLabel(key)}
                </dt>
                <dd className="mt-1 whitespace-pre-wrap break-words text-sm leading-5">
                  {approvalValue(value)}
                </dd>
              </div>
            ))}
          </dl>
        )}
        {!hasArguments && (
          <p className="text-sm text-destructive">
            No action details were generated. Do not approve this request.
          </p>
        )}
      </div>

      {previewIssue && (
        <p className="mt-2 rounded-md border border-destructive/30 bg-destructive/5 p-2 text-xs text-destructive">
          Cannot approve: {previewIssue}
        </p>
      )}
      <p className="mt-2 text-xs text-muted-foreground">
        Approval executes this exact payload. Save edits or retry with AI to
        update it before approval.
      </p>

      {aiRevisionOpen && (
        <div className="mt-3 space-y-2 rounded-lg border bg-muted/20 p-3">
          <Textarea
            value={aiRevisionInstruction}
            onChange={handleAiRevisionInstructionChange}
            placeholder="Describe how the assistant should revise this action…"
            rows={3}
            maxLength={5000}
            disabled={revisionAiBusy}
          />
          <div className="flex justify-end gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={revisionAiBusy}
              onClick={onCancelAiRevision}
            >
              Cancel
            </Button>
            <Button
              size="sm"
              disabled={!aiRevisionInstruction.trim() || revisionAiBusy}
              onClick={onGenerateAiRevision}
            >
              {revisionAiBusy ? (
                <Loader2 className="mr-1 h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="mr-1 h-3.5 w-3.5" />
              )}
              Generate revision
            </Button>
          </div>
        </div>
      )}

      <div className="mt-3 flex flex-wrap justify-end gap-2">
        <Button
          size="sm"
          variant="outline"
          disabled={actionBusy || revisionAiBusy}
          onClick={onEdit}
        >
          <Pencil className="mr-1 h-3.5 w-3.5" />
          Edit
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={actionBusy || revisionAiBusy}
          onClick={onRetryWithAI}
        >
          <Sparkles className="mr-1 h-3.5 w-3.5" />
          Retry with AI
        </Button>
        <Button
          size="sm"
          disabled={
            actionBusy ||
            revisionAiBusy ||
            isEditing ||
            aiRevisionOpen ||
            Boolean(previewIssue)
          }
          onClick={onApprove}
        >
          {actionBusy && <Loader2 className="mr-1 h-3.5 w-3.5 animate-spin" />}
          Approve
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={actionBusy || revisionAiBusy || isEditing || aiRevisionOpen}
          onClick={onDeny}
        >
          Deny
        </Button>
      </div>
    </div>
  );
}
