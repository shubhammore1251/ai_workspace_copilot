import {
  AlertTriangle,
  BookOpen,
  Check,
  ClipboardCheck,
  MessageSquareText,
  Tags,
} from "lucide-react";

export function CapabilitiesSection() {
  return (
    <section
      id="capabilities"
      className="sc-section sc-capabilities scroll-mt-24"
    >
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-14">
        <div className="grid gap-8 border-b border-[#e9e7f2] pb-12 dark:border-white/10 md:grid-cols-[.9fr_1.1fr] md:items-end">
          <div>
            <p className="sc-kicker">
              <span /> Built for support teams
            </p>
            <h2 className="sc-heading mt-5 max-w-[520px]">
              Less time sorting.
              <span className="sc-gradient-text block">
                More time resolving.
              </span>
            </h2>
          </div>
          <p className="max-w-[520px] text-sm leading-8 text-[#777587] dark:text-[#aaa7bd] md:justify-self-end">
            Give every request the context it needs—from the first look to the
            response your team chooses to send.
          </p>
        </div>

        <div className="mt-10 grid gap-4 lg:grid-cols-2">
          <article className="sc-capability-feature">
            <div className="relative z-10 max-w-[420px]">
              <span className="sc-capability-index">
                01 / TRIAGE & PRIORITY
              </span>
              <h3 className="mt-4 text-2xl font-semibold tracking-[-.05em] text-[#252338] dark:text-white sm:text-3xl">
                Know what needs attention.
              </h3>
              <p className="mt-3 text-sm leading-7 text-[#777587] dark:text-[#aaa7bd]">
                Understand ticket intent, category and urgency so your team can
                focus on the right requests.
              </p>
            </div>
            <div
              className="sc-triage-visual"
              aria-label="Illustrative ticket triage preview"
            >
              <div className="sc-mini-window">
                <div className="sc-mini-window-top">
                  <span />
                  <span />
                  <span />
                  <small>Ticket intelligence</small>
                </div>
                <div className="p-4">
                  <div className="flex items-center justify-between gap-3">
                    <strong className="text-xs text-[#252338] dark:text-white">
                      Unable to access my account
                    </strong>
                    <span className="sc-priority-high">
                      <AlertTriangle size={10} /> High
                    </span>
                  </div>
                  <p className="mt-2 text-[10px] text-[#858296]">
                    TKT-2048 · Account access
                  </p>
                  <div className="mt-4 grid grid-cols-2 gap-2">
                    <div className="sc-mini-metric">
                      <small>Category</small>
                      <strong>
                        <Tags size={11} /> Account access
                      </strong>
                    </div>
                    <div className="sc-mini-metric">
                      <small>Sentiment</small>
                      <strong>Needs attention</strong>
                    </div>
                  </div>
                  <div className="mt-3 rounded-lg bg-[#f0eeff] p-3 text-[10px] leading-5 text-[#5d50b5] dark:bg-[#5340FE]/10 dark:text-[#c4bcff]">
                    Suggested priority based on customer impact and ticket
                    context.
                  </div>
                </div>
              </div>
            </div>
          </article>

          <article className="sc-capability-knowledge">
            <div>
              <span className="sc-capability-index">
                02 / BUSINESS KNOWLEDGE
              </span>
              <h3 className="mt-4 text-xl font-semibold tracking-[-.045em] text-[#252338] dark:text-white">
                Answers grounded in your knowledge.
              </h3>
              <p className="mt-2 text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                Retrieve relevant guidance from your support documentation.
              </p>
            </div>
            <div className="sc-knowledge-stack">
              <div className="sc-knowledge-sheet">
                <span className="sc-doc-icon">
                  <BookOpen size={15} />
                </span>
                <span>
                  <strong>Account recovery guide</strong>
                  <small>Help center · Relevant passage</small>
                </span>
                <Check size={14} className="ml-auto text-emerald-500" />
              </div>
              <div className="sc-knowledge-sheet sc-knowledge-sheet-offset">
                <span className="sc-doc-icon">
                  <BookOpen size={15} />
                </span>
                <span>
                  <strong>Billing & access policy</strong>
                  <small>Company knowledge</small>
                </span>
              </div>
            </div>
          </article>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <article className="sc-capability-small">
            <div className="sc-capability-small-icon">
              <MessageSquareText size={19} />
            </div>
            <div>
              <span className="sc-capability-index">03 / RESPONSE DRAFTS</span>
              <h3 className="mt-3 text-lg font-semibold text-[#252338] dark:text-white">
                A useful starting point for every reply.
              </h3>
              <p className="mt-2 text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                Prepare context-aware drafts that operators can inspect and
                edit.
              </p>
            </div>
          </article>
          <article className="sc-capability-small">
            <div className="sc-capability-small-icon">
              <ClipboardCheck size={19} />
            </div>
            <div>
              <span className="sc-capability-index">04 / HUMAN REVIEW</span>
              <h3 className="mt-3 text-lg font-semibold text-[#252338] dark:text-white">
                Your team makes the call.
              </h3>
              <p className="mt-2 text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                Keep approval explicit before customer-facing responses or
                supported actions.
              </p>
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}
