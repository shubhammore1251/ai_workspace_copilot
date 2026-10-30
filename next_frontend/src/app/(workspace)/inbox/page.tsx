"use client";

import { useEffect, useMemo, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Inbox,
  Search,
  SearchX,
  SlidersHorizontal,
} from "lucide-react";


import {
  DemoBadge,
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
} from "@/components/primitives";
import { TicketTable } from "@/components/ticket-table";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { tickets } from "@/lib/mock-data";

const filters = {
  status: ["Open", "Awaiting review", "Escalated", "Resolved", "Rejected"],
  priority: ["Urgent", "High", "Medium", "Low"],
  category: [
    "Reporting",
    "Billing",
    "Data sync",
    "Account access",
    "Integrations",
    "General",
  ],
  source: ["Webhook", "Email inbox"],
} as const;

type FilterKey = keyof typeof filters;
type FilterState = Record<FilterKey, string>;

const initialFilters: FilterState = {
  status: "all",
  priority: "all",
  category: "all",
  source: "all",
};

const PAGE_SIZE = 5;

export default function InboxPage() {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterState>(initialFilters);
  const [page, setPage] = useState(0);
  const [view, setView] = useState<"ready" | "loading" | "error">("loading");

  useEffect(() => {
    const timeout = window.setTimeout(() => setView("ready"), 450);
    return () => window.clearTimeout(timeout);
  }, []);

  const rows = useMemo(
    () =>
      tickets.filter(
        (ticket) =>
          (!query ||
            `${ticket.subject} ${ticket.customer} ${ticket.company} ${ticket.id}`
              .toLowerCase()
              .includes(query.toLowerCase())) &&
          (filter.status === "all" || ticket.status === filter.status) &&
          (filter.priority === "all" || ticket.priority === filter.priority) &&
          (filter.category === "all" || ticket.category === filter.category) &&
          (filter.source === "all" || ticket.source === filter.source),
      ),
    [query, filter],
  );

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const currentRows = rows.slice(
    page * PAGE_SIZE,
    page * PAGE_SIZE + PAGE_SIZE,
  );

  function updateFilter(key: FilterKey, value: string) {
    setFilter((current) => ({ ...current, [key]: value }));
    setPage(0);
  }

  function clearFilters() {
    setQuery("");
    setFilter(initialFilters);
    setPage(0);
  }

  return (
    <div className="mx-auto w-full max-w-[1600px] space-y-6">
      <PageHeader
        title="Inbox"
        description="Review incoming support requests, inspect AI triage, and approve suggested replies."
        actions={
          <div className="flex items-center gap-2">
            <DemoBadge />
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setView("error")}
            >
              Preview error state
            </Button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-xl border bg-card p-4">
          <div className="flex items-center justify-between">
            <p className="text-sm text-muted-foreground">Total tickets</p>
            <Inbox className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="mt-2 text-2xl font-semibold tracking-tight">
            {tickets.length}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Across connected sources
          </p>
        </div>

        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Awaiting review</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight">
            {tickets.filter((ticket) => ticket.status === "Awaiting review").length}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Suggested replies need approval
          </p>
        </div>

        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Open tickets</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight">
            {tickets.filter((ticket) => ticket.status === "Open").length}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Requiring attention
          </p>
        </div>
      </div>

      <Panel bodyClassName="p-4 sm:p-5">
        <div className="mb-4 flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">All tickets</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Search and filter your support queue.
              </p>
            </div>
            <div className="hidden items-center gap-1.5 text-xs text-muted-foreground sm:flex">
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Filters
            </div>
          </div>

          <div className="grid gap-2 md:grid-cols-[minmax(0,1fr)_repeat(4,minmax(130px,150px))]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <input
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setPage(0);
                }}
                placeholder="Search subject, customer, or ID"
                aria-label="Search tickets"
                className="h-10 w-full rounded-lg border border-input bg-background pl-9 pr-3 text-sm outline-none transition-colors placeholder:text-muted-foreground focus:border-primary focus:ring-2 focus:ring-primary/10"
              />
            </div>

            {(Object.keys(filters) as FilterKey[]).map((key) => (
              <Select
                key={key}
                value={filter[key]}
                onValueChange={(value) => updateFilter(key, value)}
              >
                <SelectTrigger
                  aria-label={`Filter by ${key}`}
                  className="h-10 rounded-lg capitalize"
                >
                  <SelectValue placeholder={key} />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">
                    All{" "}
                    {key === "category"
                      ? "categories"
                      : key === "priority"
                        ? "priorities"
                        : key === "status"
                          ? "statuses"
                          : "sources"}
                  </SelectItem>
                  {filters[key].map((option) => (
                    <SelectItem key={option} value={option}>
                      {option}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ))}
          </div>
        </div>

        <div className="overflow-hidden rounded-lg border">
          {view === "loading" ? (
            <div className="p-4">
              <LoadingRows />
            </div>
          ) : view === "error" ? (
            <div className="p-4">
              <ErrorState
                message="Couldn't load tickets. The ticket service did not respond."
                onRetry={() => {
                  setView("loading");
                  window.setTimeout(() => setView("ready"), 450);
                }}
              />
            </div>
          ) : currentRows.length === 0 ? (
            <div className="p-8">
              <EmptyState
                icon={<SearchX className="h-5 w-5" />}
                title="No tickets match your filters"
                description="Try another search term or clear your filters."
                action={
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={clearFilters}
                  >
                    Clear filters
                  </Button>
                }
              />
            </div>
          ) : (
            <TicketTable tickets={currentRows} />
          )}
        </div>

        {view === "ready" && currentRows.length > 0 && (
          <div className="mt-4 flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-muted-foreground">
              Showing{" "}
              <span className="font-medium text-foreground">
                {page * PAGE_SIZE + 1}–
                {Math.min((page + 1) * PAGE_SIZE, rows.length)}
              </span>{" "}
              of{" "}
              <span className="font-medium text-foreground">{rows.length}</span>{" "}
              tickets
            </p>

            <div className="flex items-center justify-between gap-3 sm:justify-end">
              <span className="text-xs text-muted-foreground">
                Page {page + 1} of {totalPages}
              </span>
              <div className="flex gap-1.5">
                <Button
                  variant="outline"
                  size="icon"
                  className="h-8 w-8"
                  aria-label="Previous page"
                  disabled={page === 0}
                  onClick={() => setPage((current) => current - 1)}
                >
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="icon"
                  className="h-8 w-8"
                  aria-label="Next page"
                  disabled={page >= totalPages - 1}
                  onClick={() => setPage((current) => current + 1)}
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}