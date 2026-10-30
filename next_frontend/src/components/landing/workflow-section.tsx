import { ArrowRight, Inbox, BrainCircuit, UserRoundCheck } from "lucide-react";

const steps = [
  {
    number: "01",
    icon: Inbox,
    title: "A ticket comes in",
    description:
      "Bring customer requests into one support inbox through your connected support channels.",
    detail: "Ingest · Normalize · Deduplicate",
  },
  {
    number: "02",
    icon: BrainCircuit,
    title: "AI adds context",
    description:
      "Triage the request, recommend priority and routing, then retrieve relevant customer and help-center context.",
    detail: "Classify · Prioritize · Retrieve",
  },
  {
    number: "03",
    icon: UserRoundCheck,
    title: "Your team reviews",
    description:
      "Give operators a grounded response draft to inspect, edit and approve before they respond.",
    detail: "Draft · Review · Approve",
  },
];

export function WorkflowSection() {
  return (
    <section
      id="workflow"
      className="scroll-mt-24 bg-[#f8f7fc] py-24 dark:bg-[#151421] sm:py-32"
    >
      <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
        <div className="flex flex-col justify-between gap-7 border-b border-[#e5e2ef] pb-12 dark:border-white/10 md:flex-row md:items-end">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
              From intake to response
            </p>
            <h2 className="mt-5 max-w-xl text-4xl font-semibold leading-[1.08] tracking-[-0.055em] text-[#191827] sm:text-5xl dark:text-white">
              A clearer path to
              <br />
              <span className="text-[#5340FE]">ticket resolution.</span>
            </h2>
          </div>
          <p className="max-w-sm text-sm leading-8 text-[#777587] dark:text-[#aaa7bd]">
            AI handles the repetitive context-gathering work. Support operators
            make the decisions and own the customer conversation.
          </p>
        </div>
        <div className="mt-10 grid gap-0 lg:grid-cols-3">
          {steps.map(
            ({ number, icon: Icon, title, description, detail }, index) => (
              <article
                key={number}
                className={`relative border-b border-[#e5e2ef] py-8 dark:border-white/10 lg:border-b-0 lg:py-5 ${index > 0 ? "lg:border-l lg:border-[#e5e2ef] lg:pl-8 dark:lg:border-white/10" : "lg:pr-8"} ${index === 1 ? "lg:px-8" : ""} ${index === 2 ? "lg:pl-8" : ""}`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-5xl font-medium tracking-[-0.07em] text-[#d3cff0] dark:text-[#5340FE]/45">
                    {number}
                  </span>
                  <Icon
                    size={21}
                    strokeWidth={1.5}
                    className="text-[#5340FE]"
                  />
                </div>
                <h3 className="mt-10 text-lg font-semibold tracking-[-0.03em] text-[#252338] dark:text-white">
                  {title}
                </h3>
                <p className="mt-3 min-h-[72px] max-w-[340px] text-sm leading-7 text-[#858296] dark:text-[#aaa7bd]">
                  {description}
                </p>
                <div className="mt-7 flex items-center justify-between border-t border-[#e5e2ef] pt-5 dark:border-white/10">
                  <span className="text-[10px] font-medium tracking-wide text-[#9692a5]">
                    {detail}
                  </span>
                  {index < 2 && (
                    <ArrowRight size={16} className="text-[#5340FE]" />
                  )}
                </div>
              </article>
            ),
          )}
        </div>
      </div>
    </section>
  );
}
