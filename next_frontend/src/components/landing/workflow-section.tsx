import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  Inbox,
  UserRoundCheck,
} from "lucide-react";

const steps = [
  {
    number: "01",
    icon: Inbox,
    title: "A ticket comes in",
    detail: "One place to review incoming requests",
    tag: "INBOX",
  },
  {
    number: "02",
    icon: BrainCircuit,
    title: "AI adds context",
    detail: "Triage, priority and relevant knowledge",
    tag: "AI-ASSISTED",
  },
  {
    number: "03",
    icon: UserRoundCheck,
    title: "Your team reviews",
    detail: "Edit, approve and own the response",
    tag: "HUMAN REVIEW",
  },
];

export function WorkflowSection() {
  return (
    <section id="workflow" className="sc-section sc-workflow scroll-mt-24">
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-14">
        <div className="grid gap-8 md:grid-cols-[1fr_.75fr] md:items-end">
          <div>
            <p className="sc-kicker">
              <span /> From intake to response
            </p>
            <h2 className="sc-heading mt-5 max-w-[600px]">
              A clearer path to{" "}
              <span className="sc-gradient-text">ticket resolution.</span>
            </h2>
          </div>
          <p className="max-w-[440px] text-sm leading-8 text-[#777587] dark:text-[#aaa7bd] md:justify-self-end">
            AI helps gather context and prepare the next step. Your support
            operators stay responsible for the customer conversation.
          </p>
        </div>
        <div className="sc-journey mt-12">
          {steps.map(({ number, icon: Icon, title, detail, tag }, index) => (
            <article key={number} className="sc-journey-step">
              <div className="flex items-center justify-between">
                <span className="sc-journey-number">{number}</span>
                <span className="sc-journey-icon">
                  <Icon size={21} />
                </span>
              </div>
              <span className="sc-journey-tag">{tag}</span>
              <h3 className="mt-3 text-xl font-semibold tracking-[-.04em] text-[#252338] dark:text-white">
                {title}
              </h3>
              <p className="mt-2 max-w-[270px] text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                {detail}
              </p>
              {index === 1 && (
                <div className="sc-journey-context">
                  <span className="sc-context-dot" />
                  <span>Context gathered</span>
                  <CheckCircle2
                    size={13}
                    className="ml-auto text-emerald-500"
                  />
                </div>
              )}
              {index < 2 && (
                <ArrowRight className="sc-journey-arrow" size={18} />
              )}
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
