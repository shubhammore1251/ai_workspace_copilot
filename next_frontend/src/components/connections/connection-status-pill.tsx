type ConnectionStatusPillProps = {
  status: string;
};

const STATUS_STYLES: Record<
  string,
  { label: string; badge: string; dot: string }
> = {
  connected: {
    label: "Connected",
    badge: "border-emerald-500/20 bg-emerald-500/10 text-emerald-400",
    dot: "bg-emerald-400",
  },
  active: {
    label: "Active",
    badge: "border-emerald-500/20 bg-emerald-500/10 text-emerald-400",
    dot: "bg-emerald-400",
  },
  pending: {
    label: "Pending",
    badge: "border-amber-500/20 bg-amber-500/10 text-amber-400",
    dot: "bg-amber-400",
  },
  failed: {
    label: "Failed",
    badge: "border-red-500/20 bg-red-500/10 text-red-400",
    dot: "bg-red-400",
  },
  disconnected: {
    label: "Disconnected",
    badge: "border-border bg-muted/50 text-muted-foreground",
    dot: "bg-muted-foreground",
  },
  "not connected": {
    label: "Not connected",
    badge: "border-border bg-muted/50 text-muted-foreground",
    dot: "bg-muted-foreground",
  },
};

export function ConnectionStatusPill({ status }: ConnectionStatusPillProps) {
  const normalizedStatus = status.trim().toLowerCase().replaceAll("_", " ");
  const appearance = STATUS_STYLES[normalizedStatus] ?? {
    label: normalizedStatus.replace(/\b\w/g, (character) =>
      character.toUpperCase(),
    ),
    badge: "border-border bg-muted/50 text-muted-foreground",
    dot: "bg-muted-foreground",
  };

  return (
    <span
      role="status"
      aria-label={`Connection status: ${appearance.label}`}
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium leading-4 ${appearance.badge}`}
    >
      <span
        aria-hidden="true"
        className={`h-1.5 w-1.5 shrink-0 rounded-full ${appearance.dot}`}
      />
      {appearance.label}
    </span>
  );
}
