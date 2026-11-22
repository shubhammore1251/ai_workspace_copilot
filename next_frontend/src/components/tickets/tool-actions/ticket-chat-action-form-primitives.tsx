import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export type Channel = {
  id?: string;
  name?: string;
  num_members?: number;
  member_count?: number;
  purpose?: string;
  topic?: string | { value?: string };
};

/**
 * Composio metadata can wrap Gmail drafts in several response envelopes.
 * Normalize to an array at the boundary so render code never calls array
 * methods on an API response object.
 */
export function normalizeDraftList(
  value: unknown,
  depth = 0,
): Array<Record<string, unknown>> {
  if (depth > 6 || value == null) return [];
  if (Array.isArray(value)) {
    return value.filter(
      (item): item is Record<string, unknown> =>
        !!item && typeof item === "object" && !Array.isArray(item),
    );
  }
  if (typeof value !== "object") return [];

  const record = value as Record<string, unknown>;
  for (const key of [
    "drafts",
    "items",
    "results",
    "data",
    "response",
    "result",
    "output",
  ]) {
    if (record[key] != null) {
      const normalized = normalizeDraftList(record[key], depth + 1);
      if (normalized.length > 0 || Array.isArray(record[key]))
        return normalized;
    }
  }

  // A single draft object is also a valid provider response.
  if (record.id || record.draft_id || record.message) return [record];
  return [];
}

export function normalizeSlackChannels(value: unknown): Channel[] {
  if (Array.isArray(value)) {
    return value.filter(
      (item): item is Channel =>
        Boolean(item) && typeof item === "object" && !Array.isArray(item),
    );
  }

  if (!value || typeof value !== "object") return [];

  const record = value as Record<string, unknown>;
  for (const key of ["channels", "data", "items", "results"]) {
    const nested = record[key];
    if (nested !== undefined && nested !== value) {
      const normalized = normalizeSlackChannels(nested);
      if (normalized.length > 0 || Array.isArray(nested)) return normalized;
    }
  }

  return [];
}

export type HubSpotPipeline = {
  value: string;
  label: string;
  stages: Array<{ value: string; label: string }>;
};

export type ActionSelectOption = { value: string; label: string };

export function ActionSelect({
  value,
  onValueChange,
  placeholder,
  options,
  disabled = false,
  className,
}: {
  value: string;
  onValueChange: (value: string) => void;
  placeholder: string;
  options: ActionSelectOption[];
  disabled?: boolean;
  className?: string;
}) {
  return (
    <Select value={value} onValueChange={onValueChange} disabled={disabled}>
      <SelectTrigger
        className={`h-10 w-full rounded-lg border-input bg-background text-foreground shadow-sm ${className || ""}`}
      >
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent
        position="popper"
        sideOffset={4}
        className="z-[120] max-h-60 border-border bg-popover text-popover-foreground shadow-xl"
      >
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function readStoredSlackChannels(connectionId: string): Channel[] {
  if (typeof window === "undefined") return [];

  try {
    const stored = window.localStorage.getItem(
      `ticket-chat-slack-channels:${connectionId}`,
    );
    return stored ? normalizeSlackChannels(JSON.parse(stored)) : [];
  } catch {
    return [];
  }
}

export const inputClass =
  "h-11 w-full min-w-0 rounded-xl border border-border/80 bg-background px-3.5 text-sm text-foreground shadow-none placeholder:text-muted-foreground/70 outline-none transition-all focus-visible:border-primary/60 focus-visible:ring-2 focus-visible:ring-primary/20";
export const textareaClass =
  "min-h-28 w-full min-w-0 resize-y rounded-xl border border-border/80 bg-background p-3.5 text-sm leading-6 text-foreground shadow-none placeholder:text-muted-foreground/70 outline-none transition-all focus-visible:border-primary/60 focus-visible:ring-2 focus-visible:ring-primary/20";
