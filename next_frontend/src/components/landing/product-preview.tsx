import {
  AlertCircle,
  BookOpen,
  Check,
  Clock3,
  Inbox,
  MessageSquareText,
  Sparkles,
  UserRound,
} from "lucide-react";

const tickets = [
  {
    initials: "JD",
    name: "Jordan Davis",
    subject: "Unable to access my account",
    time: "2m",
    active: true,
    tone: "bg-[#f0eeff] text-[#5340FE]",
  },
  {
    initials: "MK",
    name: "Maya Khan",
    subject: "Duplicate charge on invoice",
    time: "18m",
    active: false,
    tone: "bg-[#eaf4ff] text-[#3976b8]",
  },
  {
    initials: "AL",
    name: "Alex Lee",
    subject: "Order hasn’t arrived",
    time: "34m",
    active: false,
    tone: "bg-[#fff2e8] text-[#b66a2b]",
  },
];

export function ProductPreview() {
  return (
    <div className="relative mx-auto w-full max-w-[720px]">
      <div className="relative overflow-hidden border border-[#e5e2ef] bg-white shadow-[0_28px_90px_-48px_rgba(39,31,94,0.38)] dark:border-white/10 dark:bg-[#191827]">
        <div className="flex h-12 items-center justify-between border-b border-[#eceaf2] px-4 dark:border-white/10">
          <div className="flex items-center gap-2">
            <span className="size-1.5 rounded-full bg-[#c7c3d5]" />
            <span className="size-1.5 rounded-full bg-[#c7c3d5]" />
            <span className="size-1.5 rounded-full bg-[#c7c3d5]" />
            <span className="ml-3 text-[11px] font-medium text-[#777587]">
              Support inbox
            </span>
          </div>
          <span className="text-[10px] font-medium uppercase tracking-[0.12em] text-[#8d899d]">
            Illustrative preview
          </span>
        </div>
        <div className="grid min-h-[440px] grid-cols-[112px_1fr] sm:grid-cols-[164px_1fr]">
          <aside className="border-r border-[#eceaf2] bg-[#fbfaff] p-2.5 dark:border-white/10 dark:bg-[#151421] sm:p-4">
            <p className="mb-3 px-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-[#a09bad]">
              Workspace
            </p>
            <div className="flex items-center gap-2 border-l-2 border-[#5340FE] bg-[#f0eeff] px-2 py-2 text-[10px] font-semibold text-[#5340FE] dark:bg-[#5340FE]/10 dark:text-[#b7aaff]">
              <Inbox size={12} /> Inbox
            </div>
            <p className="flex items-center gap-2 px-2 py-2.5 text-[10px] text-[#858296]">
              <BookOpen size={12} /> Knowledge
            </p>
            <p className="flex items-center gap-2 px-2 py-2.5 text-[10px] text-[#858296]">
              <Clock3 size={12} /> Review queue
            </p>
            <div className="mt-6 border-t border-[#e9e7f2] pt-4 dark:border-white/10">
              <p className="mb-3 px-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-[#a09bad]">
                Ticket status
              </p>
              <p className="px-2 py-1.5 text-[10px] text-[#858296]">
                Open <span className="float-right">12</span>
              </p>
              <p className="px-2 py-1.5 text-[10px] text-[#858296]">
                Pending <span className="float-right">08</span>
              </p>
            </div>
          </aside>
          <div className="min-w-0 p-3 sm:p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="text-[12px] font-semibold text-[#252338] dark:text-white">
                  Priority inbox
                </p>
                <p className="mt-1 text-[9px] text-[#9692a5]">
                  12 open tickets · sorted by priority
                </p>
              </div>
              <span className="border border-[#eae8f2] px-2 py-1 text-[9px] text-[#777587] dark:border-white/10">
                All tickets
              </span>
            </div>
            <div className="grid gap-3 md:grid-cols-[0.86fr_1.14fr]">
              <div className="space-y-2">
                {tickets.map((ticket) => (
                  <div
                    key={ticket.initials}
                    className={`border p-2.5 ${ticket.active ? "border-[#cfc8ff] bg-[#f8f7ff] dark:border-[#5340FE]/40 dark:bg-[#5340FE]/10" : "border-[#eceaf2] dark:border-white/10"}`}
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={`grid size-6 shrink-0 place-items-center text-[8px] font-semibold ${ticket.tone}`}
                      >
                        {ticket.initials}
                      </span>
                      <span className="truncate text-[9px] font-semibold text-[#454257] dark:text-[#d4d1e2]">
                        {ticket.name}
                      </span>
                      <span className="ml-auto text-[8px] text-[#9692a5]">
                        {ticket.time}
                      </span>
                    </div>
                    <p className="mt-2 truncate text-[9px] text-[#777587]">
                      {ticket.subject}
                    </p>
                    <div className="mt-2 flex items-center gap-1">
                      <span
                        className={`size-1.5 rounded-full ${ticket.active ? "bg-[#d97706]" : "bg-[#9b97a9]"}`}
                      />
                      <span className="text-[8px] text-[#9692a5]">
                        {ticket.active ? "High priority" : "Normal"}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
              <div className="min-w-0 border border-[#eceaf2] p-3 dark:border-white/10 sm:p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-[10px] font-semibold text-[#252338] dark:text-white">
                      Unable to access my account
                    </p>
                    <p className="mt-1 text-[8px] text-[#9692a5]">
                      #TK-2048 · Jordan Davis
                    </p>
                  </div>
                  <span className="shrink-0 bg-[#fff3e6] px-2 py-1 text-[8px] font-semibold text-[#b66a2b]">
                    High
                  </span>
                </div>
                <div className="mt-4 bg-[#f8f7fc] p-2.5 text-[9px] leading-5 text-[#666276] dark:bg-white/5 dark:text-[#c6c3d5]">
                  “I reset my password twice, but I still can’t sign in. I need
                  access before my team meeting.”
                </div>
                <div className="mt-3 border border-[#e6e2ff] p-2.5 dark:border-[#5340FE]/25">
                  <div className="flex items-center gap-1.5 text-[9px] font-semibold text-[#5340FE]">
                    <Sparkles size={11} /> AI triage
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    <span className="bg-[#f0eeff] px-1.5 py-1 text-[8px] text-[#5340FE] dark:bg-[#5340FE]/15">
                      Account access
                    </span>
                    <span className="bg-[#fff3e6] px-1.5 py-1 text-[8px] text-[#b66a2b]">
                      High priority
                    </span>
                  </div>
                  <p className="mt-2 text-[8px] leading-4 text-[#777587] dark:text-[#aaa7bd]">
                    Suggested route: Account support · Sentiment: frustrated
                  </p>
                </div>
                <div className="mt-3">
                  <div className="mb-2 flex items-center gap-1.5 text-[9px] font-semibold text-[#454257] dark:text-[#d4d1e2]">
                    <BookOpen size={11} className="text-[#5340FE]" /> Relevant
                    knowledge
                  </div>
                  <div className="flex items-center gap-2 border border-[#eceaf2] p-2 dark:border-white/10">
                    <BookOpen size={11} className="shrink-0 text-[#9692a5]" />
                    <span className="min-w-0 flex-1 truncate text-[8px] text-[#777587]">
                      Troubleshooting account sign-in
                    </span>
                    <Check size={11} className="text-[#2f9a69]" />
                  </div>
                </div>
                <div className="mt-3 border-t border-[#eceaf2] pt-3 dark:border-white/10">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[9px] font-semibold text-[#454257] dark:text-[#d4d1e2]">
                      <MessageSquareText size={11} className="text-[#5340FE]" />{" "}
                      Suggested reply
                    </span>
                    <span className="text-[8px] text-[#9692a5]">Draft</span>
                  </div>
                  <p className="text-[8px] leading-4 text-[#777587] dark:text-[#aaa7bd]">
                    Hi Jordan, sorry you’re having trouble signing in. Let’s
                    work through a few steps to restore access...
                  </p>
                  <div className="mt-2 flex items-center justify-between">
                    <span className="flex items-center gap-1 text-[8px] text-[#9692a5]">
                      <UserRound size={10} /> Operator review required
                    </span>
                    <span className="bg-[#5340FE] px-2 py-1.5 text-[8px] font-semibold text-white">
                      Review draft
                    </span>
                  </div>
                </div>
              </div>
            </div>
            <div className="mt-3 flex items-center gap-2 text-[8px] text-[#9692a5]">
              <AlertCircle size={11} className="text-[#5340FE]" /> AI
              suggestions are reviewed by your team before any response is sent.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
