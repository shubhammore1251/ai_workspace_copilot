export const categoryColors = [
  "#6554f5",
  "#2693e8",
  "#16b86a",
  "#f59e0b",
  "#36b7d9",
  "#d64ac8",
];

export function greeting() {
  const hour = new Date().getHours();
  return hour < 12
    ? "Good morning"
    : hour < 18
      ? "Good afternoon"
      : "Good evening";
}

export function formatDate(value: Date) {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(value);
}

export function relativeTime(value: string | null) {
  if (!value) return "—";
  const timestamp = new Date(value).getTime();
  if (!Number.isFinite(timestamp)) return "—";
  const seconds = Math.max(0, Math.floor((Date.now() - timestamp) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

export function displayName(email: string | null) {
  if (!email) return "Unknown customer";
  const local = email
    .split("@")[0]
    .replace(/[._-]+/g, " ")
    .trim();
  return local.replace(/\b\w/g, (letter) => letter.toUpperCase()) || email;
}

export function initials(name: string) {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0])
      .join("")
      .toUpperCase() || "?"
  );
}

export function humanize(value: string) {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function statusClass(status: string) {
  const normalized = status.toLowerCase();
  if (normalized === "resolved" || normalized === "completed")
    return "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400";
  if (normalized.includes("review") || normalized === "awaiting_review")
    return "bg-amber-500/10 text-amber-700 dark:text-amber-400";
  if (normalized === "failed" || normalized === "escalated")
    return "bg-red-500/10 text-red-600 dark:text-red-400";
  if (normalized === "running")
    return "bg-violet-500/10 text-violet-600 dark:text-violet-400";
  return "bg-blue-500/10 text-blue-600 dark:text-blue-400";
}

export function priorityClass(priority: string) {
  const value = priority.toLowerCase();
  if (value === "urgent") return "text-red-600 dark:text-red-400";
  if (value === "high") return "text-amber-600 dark:text-amber-400";
  if (value === "medium") return "text-blue-600 dark:text-blue-400";
  return "text-muted-foreground";
}

