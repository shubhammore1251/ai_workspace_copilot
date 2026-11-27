import {
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Inbox,
  Search,
  SlidersHorizontal,
  Sparkles,
  Ticket,
  Clock3,
  RefreshCw,
} from "lucide-react";

const metrics = [
  {
    label: "Total tickets",
    value: "248",
    detail: "Matching current filters",
    icon: Ticket,
  },
  {
    label: "Awaiting review",
    value: "18",
    detail: "Suggested replies need approval",
    icon: Clock3,
  },
  {
    label: "Open tickets",
    value: "42",
    detail: "Requiring attention",
    icon: Inbox,
  },
];

const tickets = [
  {
    subject: "Unable to access my account",
    id: "TKT-2048",
    customer: "Jordan Davis",
    email: "jordan.davis@example.com",
    category: "Account access",
    priority: "High",
    status: "Awaiting review",
    source: "Email inbox",
    tone: "amber",
  },
  {
    subject: "Duplicate charge on invoice",
    id: "TKT-2047",
    customer: "Maya Khan",
    email: "maya.khan@example.com",
    category: "Billing",
    priority: "Normal",
    status: "Open",
    source: "HubSpot",
    tone: "slate",
  },
  {
    subject: "Order hasn’t arrived",
    id: "TKT-2046",
    customer: "Alex Lee",
    email: "alex.lee@example.com",
    category: "Shipping",
    priority: "Urgent",
    status: "Open",
    source: "Email inbox",
    tone: "rose",
  },
];

function PriorityPill({ priority }: { priority: string }) {
  const styles =
    priority === "Urgent"
      ? "bg-rose-50 text-rose-700 ring-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/20"
      : priority === "High"
        ? "bg-amber-50 text-amber-700 ring-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-500/20"
        : "bg-slate-100 text-slate-600 ring-slate-200 dark:bg-white/5 dark:text-slate-300 dark:ring-white/10";

  return (
    <span
      className={`inline-flex rounded-md px-2 py-1 text-[9px] font-medium ring-1 ring-inset ${styles}`}
    >
      {priority}
    </span>
  );
}

function StatusPill({ status }: { status: string }) {
  const isReview = status === "Awaiting review";
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap text-[9px] ${isReview ? "text-violet-700 dark:text-violet-300" : "text-emerald-700 dark:text-emerald-300"}`}
    >
      <span
        className={`size-1.5 rounded-full ${isReview ? "bg-violet-500" : "bg-emerald-500"}`}
      />
      {status}
    </span>
  );
}

export function ProductPreview() {
  return (
    <div className="relative mx-auto w-full max-w-[900px]">
      <div className="overflow-hidden rounded-2xl border border-[#e7e5ef] bg-white shadow-[0_36px_110px_-48px_rgba(39,31,94,0.48)] dark:border-white/10 dark:bg-[#191827]">
        <div className="flex h-11 items-center justify-between border-b border-[#eceaf2] px-4 dark:border-white/10 sm:px-5">
          <div className="flex items-center gap-2">
            <span className="size-1.5 rounded-full bg-[#c7c3d5]" />
            <span className="size-1.5 rounded-full bg-[#c7c3d5]" />
            <span className="size-1.5 rounded-full bg-[#c7c3d5]" />
            <span className="ml-2.5 text-[10px] font-medium text-[#777587] dark:text-[#aaa7bd]">
              Support Copilot
            </span>
          </div>
          <span className="text-[9px] font-medium uppercase tracking-[0.12em] text-[#9692a5]">
            Illustrative product preview
          </span>
        </div>

        <div className="space-y-3 p-3 sm:space-y-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-semibold text-[#252338] dark:text-white sm:text-base">
                  Inbox
                </h3>
                <span className="rounded-full bg-[#f0eeff] px-2 py-0.5 text-[8px] font-medium text-[#5340fe] dark:bg-[#5340fe]/15 dark:text-[#b6aaff]">
                  Support workspace
                </span>
              </div>
              <p className="mt-1 text-[9px] text-[#858296] sm:text-[10px]">
                Review incoming support requests, inspect AI triage, and approve
                suggested replies.
              </p>
            </div>
            <span className="inline-flex h-7 items-center gap-1.5 rounded-md border border-[#eae8f2] px-2.5 text-[9px] font-medium text-[#555267] dark:border-white/10 dark:text-[#d4d1e2]">
              <RefreshCw size={10} /> Sync from HubSpot
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#eae8f2] bg-[#fcfbfe] p-2.5 dark:border-white/10 dark:bg-white/[0.025]">
            <div className="min-w-[150px] flex-1">
              <p className="text-[9px] font-semibold text-[#454257] dark:text-[#d4d1e2]">
                Find a ticket by reference
              </p>
              <p className="mt-0.5 text-[8px] text-[#9692a5]">
                Search using an internal ID or external reference.
              </p>
            </div>
            <span className="flex h-7 min-w-[150px] flex-1 items-center gap-1.5 rounded-md border border-[#e7e5ef] bg-white px-2 text-[8px] text-[#aaa7b8] dark:border-white/10 dark:bg-[#191827]">
              <Search size={10} /> Enter ticket reference
            </span>
            <span className="inline-flex h-7 items-center rounded-md bg-[#5340fe] px-3 text-[8px] font-semibold text-white">
              Find ticket
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 sm:gap-3">
            {metrics.map(({ label, value, detail, icon: Icon }) => (
              <div
                key={label}
                className="rounded-lg border border-[#eae8f2] bg-white p-2.5 dark:border-white/10 dark:bg-white/[0.025] sm:p-3"
              >
                <div className="flex items-center justify-between gap-1">
                  <p className="text-[8px] text-[#858296] sm:text-[9px]">
                    {label}
                  </p>
                  <Icon size={11} className="text-[#9692a5]" />
                </div>
                <p className="mt-1.5 text-lg font-semibold leading-none text-[#252338] dark:text-white sm:text-xl">
                  {value}
                </p>
                <p className="mt-1 hidden text-[8px] text-[#9692a5] sm:block">
                  {detail}
                </p>
              </div>
            ))}
          </div>

          <div className="overflow-hidden rounded-lg border border-[#eae8f2] dark:border-white/10">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#eae8f2] p-2.5 dark:border-white/10 sm:p-3">
              <div>
                <p className="text-[10px] font-semibold text-[#353247] dark:text-[#f5f4fa]">
                  All tickets
                </p>
                <p className="mt-0.5 text-[8px] text-[#9692a5]">
                  Search and filter your support queue.
                </p>
              </div>
              <span className="inline-flex items-center gap-1 text-[8px] text-[#777587] dark:text-[#aaa7bd]">
                <SlidersHorizontal size={10} /> Filters
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5 border-b border-[#eae8f2] p-2.5 dark:border-white/10">
              <span className="flex h-7 min-w-[145px] flex-1 items-center gap-1.5 rounded-md border border-[#e7e5ef] px-2 text-[8px] text-[#aaa7b8] dark:border-white/10">
                <Search size={10} /> Search subject, customer, or ID
              </span>
              {[
                "All statuses",
                "All priorities",
                "All categories",
                "All sources",
              ].map((filter) => (
                <span
                  key={filter}
                  className="flex h-7 items-center gap-2 rounded-md border border-[#e7e5ef] px-2 text-[8px] text-[#777587] dark:border-white/10 dark:text-[#aaa7bd]"
                >
                  {filter} <span className="text-[#aaa7b8]">⌄</span>
                </span>
              ))}
            </div>

            <div className="overflow-hidden">
              <div className="grid grid-cols-[minmax(0,1.7fr)_minmax(75px,0.8fr)_minmax(65px,0.7fr)_minmax(75px,0.8fr)] gap-2 bg-[#faf9fc] px-3 py-2 text-[8px] font-medium text-[#858296] dark:bg-white/[0.035] sm:grid-cols-[minmax(0,1.8fr)_minmax(90px,0.8fr)_minmax(75px,0.7fr)_minmax(100px,0.9fr)_minmax(80px,0.8fr)]">
                <span>Subject / Customer</span>
                <span>Category</span>
                <span>Priority</span>
                <span>Status</span>
                <span className="hidden sm:block">Source</span>
              </div>
              {tickets.map((ticket) => (
                <div
                  key={ticket.id}
                  className="grid grid-cols-[minmax(0,1.7fr)_minmax(75px,0.8fr)_minmax(65px,0.7fr)_minmax(75px,0.8fr)] items-center gap-2 border-t border-[#efedf4] px-3 py-2.5 dark:border-white/[0.07] sm:grid-cols-[minmax(0,1.8fr)_minmax(90px,0.8fr)_minmax(75px,0.7fr)_minmax(100px,0.9fr)_minmax(80px,0.8fr)]"
                >
                  <div className="min-w-0">
                    <p className="truncate text-[8px] font-semibold text-[#454257] dark:text-[#e1deed] sm:text-[9px]">
                      {ticket.subject}
                    </p>
                    <p className="mt-0.5 truncate text-[7px] text-[#9692a5]">
                      {ticket.id} · {ticket.customer}
                    </p>
                  </div>
                  <span className="truncate text-[8px] text-[#777587] dark:text-[#aaa7bd]">
                    {ticket.category}
                  </span>
                  <span>
                    <PriorityPill priority={ticket.priority} />
                  </span>
                  <StatusPill status={ticket.status} />
                  <span className="hidden truncate text-[8px] text-[#777587] dark:text-[#aaa7bd] sm:block">
                    {ticket.source}
                  </span>
                </div>
              ))}
            </div>

            <div className="flex items-center justify-between border-t border-[#eae8f2] px-3 py-2 dark:border-white/10">
              <p className="text-[8px] text-[#9692a5]">
                Showing{" "}
                <strong className="font-semibold text-[#555267] dark:text-[#d4d1e2]">
                  1–10
                </strong>{" "}
                of{" "}
                <strong className="font-semibold text-[#555267] dark:text-[#d4d1e2]">
                  248
                </strong>{" "}
                tickets
              </p>
              <div className="flex items-center gap-2 text-[8px] text-[#858296]">
                <span>Page 1 of 25</span>
                <span className="flex size-5 items-center justify-center rounded border border-[#eae8f2] dark:border-white/10">
                  <ChevronLeft size={10} />
                </span>
                <span className="flex size-5 items-center justify-center rounded border border-[#eae8f2] dark:border-white/10">
                  <ChevronRight size={10} />
                </span>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1.5 px-0.5 text-[8px] text-[#9692a5]">
            <Sparkles size={10} className="text-[#7968ff]" />
            AI-assisted triage and suggested replies stay under your team’s
            control.
            <span className="ml-auto hidden items-center gap-1 sm:inline-flex">
              <CircleHelp size={9} /> Preview data
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
