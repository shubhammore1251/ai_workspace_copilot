import {
  ArrowUpRight,
  Building2,
  Headset,
  ShoppingBag,
  Workflow,
} from "lucide-react";

const audiences = [
  {
    icon: ShoppingBag,
    number: "01",
    title: "E-commerce & D2C brands",
    description:
      "Handle the growing volume of order, payment, delivery, return and refund questions without losing sight of urgent customer issues.",
    examples: ["Order and delivery questions", "Payments, returns and refunds"],
  },
  {
    icon: Building2,
    number: "02",
    title: "Online service businesses",
    description:
      "Give customers clearer, more consistent help with account access, subscriptions, product usage and service-related requests.",
    examples: ["Account and subscription support", "Product and service questions"],
  },
  {
    icon: Headset,
    number: "03",
    title: "Growing support teams",
    description:
      "Bring incoming requests into a more structured workflow so operators can prioritize work, review suggested replies and stay in control.",
    examples: ["Shared ticket visibility", "Human-reviewed responses"],
  },
];

const differentiators = [
  {
    icon: Workflow,
    title: "A workflow, not just a reply generator",
    description:
      "Move from incoming request to triage, prioritization, review and resolution in one connected support workflow.",
  },
  {
    icon: Headset,
    title: "People stay in control",
    description:
      "AI can prepare and recommend. Your team reviews the context and decides what gets sent or escalated.",
  },
  {
    icon: Building2,
    title: "Built around your business knowledge",
    description:
      "Ground support responses in your own policies and documentation, so answers reflect how your business actually works.",
  },
];

export function WhoWeHelpSection() {
  return (
    <section
      id="who-we-help"
      className="scroll-mt-24 bg-white py-24 dark:bg-[#11101a] sm:py-32"
    >
      <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
        <div className="grid gap-10 border-b border-[#e9e7f2] pb-14 dark:border-white/10 lg:grid-cols-[0.9fr_1.1fr] lg:items-end">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
              About Support Copilot
            </p>
            <h2 className="mt-5 max-w-xl text-4xl font-semibold leading-[1.08] tracking-[-0.055em] text-[#191827] sm:text-5xl dark:text-white">
              Support that keeps up as
              <span className="text-[#5340FE]"> your business grows.</span>
            </h2>
          </div>
          <p className="max-w-2xl text-sm leading-8 text-[#777587] lg:justify-self-end dark:text-[#aaa7bd]">
            Support Copilot is an AI-assisted support workspace for businesses
            handling an increasing volume of customer requests. It helps teams
            bring tickets into one workflow, understand what needs attention
            and prepare informed responses—while keeping people responsible
            for customer-facing decisions.
          </p>
        </div>

        <div className="mt-14">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
                Who we help
              </p>
              <h3 className="mt-3 text-2xl font-semibold tracking-[-0.045em] text-[#191827] dark:text-white sm:text-3xl">
                Made for growing support operations.
              </h3>
            </div>
            <p className="max-w-md text-sm leading-7 text-[#858296] dark:text-[#aaa7bd]">
              Especially useful when customer conversations are becoming
              harder to manage across products, channels and teams.
            </p>
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {audiences.map(({ icon: Icon, number, title, description, examples }) => (
              <article
                key={number}
                className="flex h-full flex-col border border-[#e9e7f2] bg-[#fbfaff] p-6 dark:border-white/10 dark:bg-[#191827] sm:p-7"
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium tabular-nums text-[#a09bad]">
                    /{number}
                  </span>
                  <Icon size={20} strokeWidth={1.6} className="text-[#5340FE]" />
                </div>
                <h4 className="mt-8 text-lg font-semibold tracking-[-0.03em] text-[#252338] dark:text-white">
                  {title}
                </h4>
                <p className="mt-3 flex-1 text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                  {description}
                </p>
                <ul className="mt-6 space-y-2 border-t border-[#e9e7f2] pt-5 dark:border-white/10">
                  {examples.map((example) => (
                    <li
                      key={example}
                      className="flex items-center gap-2 text-[11px] font-medium text-[#555268] dark:text-[#d4d1e2]"
                    >
                      <span className="size-1.5 rounded-full bg-[#5340FE]" />
                      {example}
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </div>

        <div className="mt-20 grid gap-10 border-t border-[#e9e7f2] pt-14 dark:border-white/10 lg:grid-cols-[0.75fr_1.25fr]">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
              Why Support Copilot
            </p>
            <h3 className="mt-4 max-w-sm text-3xl font-semibold leading-[1.12] tracking-[-0.05em] text-[#191827] dark:text-white sm:text-4xl">
              More context for every support decision.
            </h3>
            <p className="mt-5 max-w-sm text-sm leading-7 text-[#858296] dark:text-[#aaa7bd]">
              The goal is not to remove the support operator. It is to reduce
              repetitive work and give the team better information at each step.
            </p>
            <a
              href="#workflow"
              className="mt-7 inline-flex items-center gap-2 text-sm font-semibold text-[#5340FE] transition-colors hover:text-[#4431e8]"
            >
              Explore the workflow <ArrowUpRight size={15} />
            </a>
          </div>

          <div className="grid gap-0 sm:grid-cols-3">
            {differentiators.map(({ icon: Icon, title, description }, index) => (
              <article
                key={title}
                className={`border-t border-[#e9e7f2] py-6 dark:border-white/10 sm:px-5 sm:py-2 sm:first:pl-0 ${
                  index > 0 ? "sm:border-l sm:border-[#e9e7f2] dark:sm:border-white/10" : ""
                }`}
              >
                <Icon size={19} strokeWidth={1.6} className="text-[#5340FE]" />
                <h4 className="mt-5 text-sm font-semibold leading-6 text-[#252338] dark:text-white">
                  {title}
                </h4>
                <p className="mt-3 text-[12px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                  {description}
                </p>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
