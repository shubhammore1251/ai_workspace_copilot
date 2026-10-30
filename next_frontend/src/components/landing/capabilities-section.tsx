import {
  Tags,
  AlertTriangle,
  Route,
  BookOpen,
  MessageSquareText,
  ClipboardCheck,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

const capabilities: {
  number: string;
  icon: LucideIcon;
  title: string;
  description: string;
}[] = [
  {
    number: "01",
    icon: Tags,
    title: "Consistent ticket triage",
    description:
      "Classify incoming requests by topic, intent and sentiment so operators can understand what needs attention.",
  },
  {
    number: "02",
    icon: AlertTriangle,
    title: "Priority recommendations",
    description:
      "Highlight urgency and customer impact to help your team focus on the tickets that matter most.",
  },
  {
    number: "03",
    icon: Route,
    title: "Smarter routing",
    description:
      "Recommend the right support queue or team based on the ticket context and its category.",
  },
  {
    number: "04",
    icon: BookOpen,
    title: "Relevant knowledge",
    description:
      "Retrieve useful help-center articles and company guidance to ground every suggested response.",
  },
  {
    number: "05",
    icon: MessageSquareText,
    title: "Resolution drafts",
    description:
      "Prepare clear, context-aware reply drafts that operators can edit before responding to customers.",
  },
  {
    number: "06",
    icon: ClipboardCheck,
    title: "Human review",
    description:
      "Keep operators in control with an explicit review step before a response or action is approved.",
  },
];

export function CapabilitiesSection() {
  return (
    <section
      id="capabilities"
      className="scroll-mt-24 bg-white py-24 dark:bg-[#11101a] sm:py-32"
    >
      <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
        <div className="grid gap-8 border-b border-[#e9e7f2] pb-12 dark:border-white/10 md:grid-cols-[0.8fr_1.2fr] md:items-end">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
              Built for support teams
            </p>
            <h2 className="mt-5 max-w-md text-4xl font-semibold leading-[1.08] tracking-[-0.055em] text-[#191827] sm:text-5xl dark:text-white">
              Less time sorting.
              <br />
              <span className="text-[#5340FE]">More time resolving.</span>
            </h2>
          </div>
          <p className="max-w-xl text-sm leading-8 text-[#777587] md:justify-self-end dark:text-[#aaa7bd]">
            A focused set of AI-assisted capabilities that helps operators move
            from a new ticket to a well-informed response, without handing
            control away.
          </p>
        </div>
        <div className="mt-4 grid md:grid-cols-2 lg:grid-cols-3">
          {capabilities.map(
            ({ number, icon: Icon, title, description }, index) => (
              <article
                key={number}
                className={`min-h-[220px] border-b border-[#e9e7f2] py-8 dark:border-white/10 md:px-7 ${index % 3 !== 0 ? "md:border-l md:border-[#e9e7f2] dark:md:border-white/10" : "md:pl-0"} ${index % 3 === 2 ? "md:pr-0" : ""}`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium tabular-nums text-[#a09bad]">
                    /{number}
                  </span>
                  <Icon
                    size={19}
                    strokeWidth={1.6}
                    className="text-[#5340FE]"
                  />
                </div>
                <h3 className="mt-8 text-[17px] font-semibold tracking-[-0.025em] text-[#252338] dark:text-white">
                  {title}
                </h3>
                <p className="mt-3 max-w-[330px] text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                  {description}
                </p>
              </article>
            ),
          )}
        </div>
      </div>
    </section>
  );
}
