import {
  Check,
  LockKeyhole,
  MessageSquareText,
  ShieldCheck,
  UserRoundCheck,
} from "lucide-react";

export function SecuritySection() {
  return (
    <section
      id="security"
      className="scroll-mt-24 bg-white py-24 dark:bg-[#11101a] sm:py-32"
    >
      <div className="mx-auto grid max-w-[1440px] items-center gap-16 px-5 sm:px-8 lg:grid-cols-[0.9fr_1.1fr] lg:gap-24 lg:px-14">
        <div>
          <div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
            <ShieldCheck size={15} /> Operator-controlled workflow
          </div>
          <h2 className="mt-6 max-w-lg text-4xl font-semibold leading-[1.08] tracking-[-0.055em] text-[#191827] sm:text-5xl dark:text-white">
            AI prepares the response.{" "}
            <span className="text-[#5340FE]">Your team decides.</span>
          </h2>
          <p className="mt-6 max-w-lg text-sm leading-8 text-[#777587] dark:text-[#aaa7bd]">
            AI suggestions are there to support operators, not replace their
            judgment. Every response stays a draft until a person has reviewed
            and explicitly approved it.
          </p>
          <ul className="mt-9 space-y-4">
            {[
              "Keep customer and workspace data isolated",
              "Ground drafts in relevant support knowledge",
              "Require operator review before a response is sent",
            ].map((item) => (
              <li
                key={item}
                className="flex items-start gap-3 text-sm text-[#555268] dark:text-[#c6c3d5]"
              >
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center bg-[#f0eeff] text-[#5340FE] dark:bg-[#5340FE]/15">
                  <Check size={12} />
                </span>
                {item}
              </li>
            ))}
          </ul>
        </div>
        <div className="border border-[#e5e2ef] bg-[#fbfaff] p-5 sm:p-8 dark:border-white/10 dark:bg-[#191827]">
          <div className="flex items-center justify-between border-b border-[#e9e7f2] pb-5 dark:border-white/10">
            <div className="flex items-center gap-3">
              <span className="grid size-10 place-items-center bg-[#f0eeff] text-[#5340FE] dark:bg-[#5340FE]/15">
                <MessageSquareText size={18} />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-[#252338] dark:text-white">
                  Response draft
                </h3>
                <p className="mt-1 text-[11px] text-[#9692a5]">
                  Ticket #TK-2048 · Jordan Davis
                </p>
              </div>
            </div>
            <span className="border border-[#d8d2ff] bg-[#f0eeff] px-2.5 py-1 text-[10px] font-semibold text-[#5340FE] dark:border-[#5340FE]/30 dark:bg-[#5340FE]/10">
              Needs review
            </span>
          </div>
          <div className="mt-6 bg-white p-5 dark:bg-[#201e30]">
            <div className="flex items-center gap-2 border-b border-[#eceaf2] pb-4 dark:border-white/10">
              <UserRoundCheck size={14} className="text-[#5340FE]" />
              <span className="text-xs font-semibold text-[#555268] dark:text-[#d4d1e2]">
                Suggested reply
              </span>
            </div>
            <p className="mt-4 text-xs leading-6 text-[#777587] dark:text-[#aaa7bd]">
              Hi Jordan, I’m sorry you’re having trouble accessing your account.
              I can help you work through this. Please try the account recovery
              steps below, and let us know if you still can’t sign in so we can
              investigate further.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="border border-[#eae8f2] px-2 py-1 text-[9px] text-[#777587] dark:border-white/10">
                Source: Sign-in troubleshooting
              </span>
              <span className="border border-[#eae8f2] px-2 py-1 text-[9px] text-[#777587] dark:border-white/10">
                AI-generated draft
              </span>
            </div>
          </div>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2 text-[11px] font-medium text-[#777587] dark:text-[#aaa7bd]">
              <LockKeyhole size={13} className="text-[#5340FE]" /> Not sent
              automatically
            </div>
            <div className="flex gap-2">
              <span className="inline-flex items-center gap-1.5 border border-[#e5e2ef] px-3 py-2 text-[11px] font-semibold text-[#777587] dark:border-white/10">
                <Check size={12} /> Edit draft
              </span>
              <span className="inline-flex items-center gap-1.5 bg-[#5340FE] px-3 py-2 text-[11px] font-semibold text-white">
                Review & approve
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
