"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";
import { useRouter } from "next/navigation";
import {
  ChevronLeft,
  ChevronRight,
  Inbox,
  Loader2,
  RefreshCw,
  Search,
  SearchX,
  SlidersHorizontal,
} from "lucide-react";
import { toast } from "sonner";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
} from "@/components/primitives";
import { ConfirmDelete } from "@/components/tickets/ticket-dialogs";
import { TicketTable } from "@/components/ticket-table";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ticketsApi, type BackendTicket } from "@/lib/api/services/tickets";
import type { Ticket } from "@/lib/mock-data";
import { useTicketStore } from "@/store/ticket-store";

const filterOptions = {
  status: [
    ["open", "Open"],
    ["triaged", "Triaged"],
    ["awaiting_review", "Awaiting review"],
    ["escalated", "Escalated"],
    ["resolved", "Resolved"],
    ["spam", "Spam"],
    ["rejected", "Rejected"],
    ["approved_for_manual_send", "Approved for manual send"],
    ["awaiting_customer", "Awaiting customer"],
  ],
  priority: [
    ["urgent", "Urgent"],
    ["high", "High"],
    ["normal", "Normal"],
    ["low", "Low"],
  ],
  category: [
    ["reporting", "Reporting"],
    ["billing", "Billing"],
    ["account_access", "Account access"],
    ["integration", "Integration"],
    ["bug", "Bug"],
    ["shipping", "Shipping"],
    ["order", "Order"],
    ["how_to", "How-to"],
    ["other", "Other"],
  ],
  source: [
    ["portal", "Portal"],
    ["email", "Email inbox"],
    ["slack", "Slack"],
    ["teams", "Teams"],
    ["api", "API"],
    ["webhook", "Webhook"],
    ["web_form", "Web form"],
    ["hubspot", "HubSpot"],
  ],
} as const;

type FilterKey = keyof typeof filterOptions;
type Filters = Record<FilterKey, string>;

const initialFilters: Filters = {
  status: "all",
  priority: "all",
  category: "all",
  source: "all",
};

function toTicket(item: BackendTicket): Ticket {
  const statusMap: Record<string, Ticket["status"]> = {
    open: "Open",
    triaged: "Open",
    waiting_for_customer: "Open",
    awaiting_review: "Awaiting review",
    escalated: "Escalated",
    resolved: "Resolved",
    rejected: "Rejected",
    approved_for_manual_send: "Awaiting review",
    awaiting_customer: "Awaiting customer",
    possible_duplicate: "Open",
    spam: "Spam",
  };
  const categoryMap: Record<string, Ticket["category"]> = {
    reporting: "Reporting",
    billing: "Billing",
    account_access: "Account access",
    integration: "Integrations",
    bug: "General",
    shipping: "General",
    order: "General",
    how_to: "General",
    other: "General",
  };
  const priorityMap: Record<string, Ticket["priority"]> = {
    urgent: "Urgent",
    high: "High",
    normal: "Medium",
    low: "Low",
  };
  const sourceMap: Record<string, Ticket["source"]> = {
    email: "Email inbox",
    webhook: "Webhook",
    api: "Webhook",
    portal: "Webhook",
    slack: "Webhook",
    teams: "Webhook",
    hubspot: "HubSpot",
  };
  const email = item.customer_email || "Customer email unavailable";
  return {
    id: item.id,
    subject: item.subject,
    customer: email,
    email,
    company: "—",
    category: categoryMap[item.category || "other"] || "General",
    priority: priorityMap[item.priority] || "Medium",
    status: statusMap[item.status] || "Open",
    source: sourceMap[item.source] || "Webhook",
    received: new Date(item.created_at).toLocaleString(),
    message: item.body,
    triage: { signals: [], recommendedAction: "" },
    history: [],
    draft: String(item.resolution?.draft_response || ""),
    draftStatus: item.resolution?.draft_response
      ? "Generated"
      : "Not generated",
    reviewStatus: "Pending review",
    passages: [],
  };
}

export default function InboxPage() {
  const router = useRouter();
  const [lookupReference, setLookupReference] = useState("");
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  // The search runs on the database, so wait until typing pauses.
  const [search, setSearch] = useState("");
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const latestRequest = useRef(0);
  const [filter, setFilter] = useState<Filters>(initialFilters);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [tickets, setTickets] = useState<BackendTicket[]>([]);
  const [total, setTotal] = useState(0);
  const awaitingReview = useTicketStore((state) => state.awaitingReview);
  const openTickets = useTicketStore((state) => state.open);
  const refreshTicketCounts = useTicketStore(
    (state) => state.refreshTicketCounts,
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hubSpotSyncing, setHubSpotSyncing] = useState(false);
  const [hubSpotCursor, setHubSpotCursor] = useState<string | null>(null);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const params = {
        limit: pageSize,
        offset: page * pageSize,
        ...(search ? { search } : {}),
        ...(filter.status !== "all" ? { status: filter.status } : {}),
        ...(filter.priority !== "all" ? { priority: filter.priority } : {}),
        ...(filter.category !== "all" ? { category: filter.category } : {}),
        ...(filter.source !== "all" ? { source: filter.source } : {}),
      };

      const request = ++latestRequest.current;
      const result = await ticketsApi.list(params);
      // A slower, older response must not replace newer results.
      if (request !== latestRequest.current) return;
      const totalTickets = result.pagination?.total;

      if (totalTickets == null) {
        throw new Error("Ticket pagination metadata is missing.");
      }

      setTickets(result.data);
      setTotal(totalTickets);
      await refreshTicketCounts();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load tickets.");
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, search, filter, refreshTicketCounts]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSearch(query.trim());
      setPage(0);
    }, 400);
    return () => window.clearTimeout(timer);
  }, [query]);

  const handleRunAI = async (ticketId: string) => {
    try {
      await ticketsApi.resolve(ticketId);
      toast.success("Marked as not spam. Generating a response.");
      await loadTickets();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not start AI.");
    }
  };

  const handleConfirmDelete = async () => {
    if (!pendingDelete) return;
    try {
      await ticketsApi.deleteTicket(pendingDelete);
      toast.success("Ticket deleted.");
      await loadTickets();
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Could not delete ticket.",
      );
    } finally {
      setPendingDelete(null);
    }
  };

  useEffect(() => {
    void loadTickets();
  }, [loadTickets]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const lookupTicket = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const reference = lookupReference.trim();
    if (!reference || lookupLoading) return;
    setLookupLoading(true);
    setLookupError(null);
    try {
      const result = await ticketsApi.lookup(reference);
      router.push(`/inbox/${encodeURIComponent(result.ticket.id)}`);
    } catch (err) {
      setLookupError(
        err instanceof Error ? err.message : "Ticket reference was not found.",
      );
    } finally {
      setLookupLoading(false);
    }
  };
  const syncHubSpotTickets = async () => {
    if (hubSpotSyncing) return;
    setHubSpotSyncing(true);
    try {
      const result = await ticketsApi.syncHubSpot(
        100,
        undefined,
        hubSpotCursor,
      );
      setHubSpotCursor(result.next_cursor);
      const summary = `Fetched ${result.fetched}; imported ${result.imported}; skipped ${result.skipped}; failed ${result.failed}.`;
      if (result.failed > 0) {
        toast.warning(`HubSpot sync completed with errors. ${summary}`);
      } else {
        toast.success(`HubSpot sync completed. ${summary}`);
      }
      if (result.has_more) {
        toast.info(
          "More HubSpot tickets are available. Run sync again to import the next batch.",
        );
      } else {
        setHubSpotCursor(null);
      }
      if (page === 0) {
        await loadTickets();
      } else {
        setPage(0);
      }
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to sync HubSpot tickets.",
      );
    } finally {
      setHubSpotSyncing(false);
    }
  };

  const clearFilters = () => {
    setQuery("");
    setFilter(initialFilters);
    setPage(0);
  };

  const handleSyncHubSpot = () => void syncHubSpotTickets();
  const handleLookupReferenceChange = (
    event: ChangeEvent<HTMLInputElement>,
  ) => {
    setLookupReference(event.target.value);
    setLookupError(null);
  };
  const handleSearchChange = (event: ChangeEvent<HTMLInputElement>) => {
    setQuery(event.target.value);
  };
  const handleFilterChange = (key: FilterKey) => (value: string) => {
    setFilter((current) => ({ ...current, [key]: value }));
    setPage(0);
  };
  const handleLoadTickets = () => void loadTickets();
  const handlePageSizeChange = (value: string) => {
    setPageSize(Number(value));
    setPage(0);
  };
  const handlePreviousPage = () => setPage((current) => current - 1);
  const handleNextPage = () => setPage((current) => current + 1);

  return (
    <div className="mx-auto w-full max-w-[1600px] space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <PageHeader
          title="Inbox"
          description="Review incoming support requests, inspect AI triage, and approve suggested replies."
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleSyncHubSpot}
          disabled={hubSpotSyncing}
          className="shrink-0"
        >
          {hubSpotSyncing ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <RefreshCw className="mr-2 h-4 w-4" />
          )}
          {hubSpotSyncing
            ? "Syncing HubSpot…"
            : hubSpotCursor
              ? "Sync next HubSpot batch"
              : "Sync from HubSpot"}
        </Button>
      </div>
      <form
        onSubmit={lookupTicket}
        className="flex flex-col gap-2 rounded-xl border bg-card p-4 sm:flex-row sm:flex-wrap sm:items-center"
      >
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">Find a ticket by reference</p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Search using an internal ticket ID or an external reference such as
            E2E-REGRESSION-REFUND-001.
          </p>
        </div>
        <input
          value={lookupReference}
          onChange={handleLookupReferenceChange}
          placeholder="Enter ticket reference"
          maxLength={500}
          className="h-9 min-w-0 rounded-md border bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring sm:w-72"
        />
        <Button
          type="submit"
          size="sm"
          disabled={!lookupReference.trim() || lookupLoading}
        >
          {lookupLoading ? "Searching…" : "Find ticket"}
        </Button>
        {lookupError && (
          <p className="text-xs text-destructive sm:basis-full">
            {lookupError}
          </p>
        )}
      </form>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-xl border bg-card p-4">
          <div className="flex items-center justify-between">
            <p className="text-sm text-muted-foreground">Total tickets</p>
            <Inbox className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="mt-2 text-2xl font-semibold">{total}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Matching current filters
          </p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Awaiting review</p>
          <p className="mt-2 text-2xl font-semibold">{awaitingReview}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Suggested replies need approval
          </p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <p className="text-sm text-muted-foreground">Open tickets</p>
          <p className="mt-2 text-2xl font-semibold">{openTickets}</p>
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
              <SlidersHorizontal className="h-3.5 w-3.5" /> Filters
            </div>
          </div>
          <div className="grid gap-2 md:grid-cols-[minmax(0,1fr)_repeat(4,minmax(130px,150px))]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <input
                value={query}
                onChange={handleSearchChange}
                placeholder="Search subject, customer, or ID"
                aria-label="Search tickets"
                className="h-10 w-full rounded-lg border border-input bg-background pl-9 pr-3 text-sm outline-none placeholder:text-muted-foreground focus:border-primary focus:ring-2 focus:ring-primary/10"
              />
            </div>
            {(Object.keys(filterOptions) as FilterKey[]).map((key) => (
              <Select
                key={key}
                value={filter[key]}
                onValueChange={handleFilterChange(key)}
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
                  {filterOptions[key].map(([value, label]) => (
                    <SelectItem key={value} value={value}>
                      {label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ))}
          </div>
        </div>
        <div className="overflow-hidden rounded-lg border">
          {loading ? (
            <div className="p-4">
              <LoadingRows />
            </div>
          ) : error ? (
            <div className="p-4">
              <ErrorState message={error} onRetry={handleLoadTickets} />
            </div>
          ) : tickets.length === 0 ? (
            <div className="p-8">
              <EmptyState
                icon={<SearchX className="h-5 w-5" />}
                title="No tickets match your filters"
                description="Try another search term or clear your filters."
                action={
                  <Button variant="outline" size="sm" onClick={clearFilters}>
                    Clear filters
                  </Button>
                }
              />
            </div>
          ) : (
            <TicketTable
              tickets={tickets.map(toTicket)}
              onDelete={setPendingDelete}
              onRunAI={handleRunAI}
            />
          )}
        </div>
        {!loading && !error && total > 0 && (
          <div className="mt-4 flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-muted-foreground">
              Showing{" "}
              <span className="font-medium text-foreground">
                {page * pageSize + 1}–{Math.min((page + 1) * pageSize, total)}
              </span>{" "}
              of <span className="font-medium text-foreground">{total}</span>{" "}
              tickets
            </p>
            <div className="flex items-center justify-between gap-3 sm:justify-end">
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">Rows</span>
                <Select
                  value={String(pageSize)}
                  onValueChange={handlePageSizeChange}
                >
                  <SelectTrigger
                    aria-label="Rows per page"
                    className="h-8 w-[76px]"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {[2, 5, 10, 20, 50].map((size) => (
                      <SelectItem key={size} value={String(size)}>
                        {size}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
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
                  onClick={handlePreviousPage}
                >
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="icon"
                  className="h-8 w-8"
                  aria-label="Next page"
                  disabled={page >= totalPages - 1}
                  onClick={handleNextPage}
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        )}
      </Panel>
      <ConfirmDelete
        open={pendingDelete !== null}
        onCancel={() => setPendingDelete(null)}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
