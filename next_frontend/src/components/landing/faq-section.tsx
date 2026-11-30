import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";

const faqs = [
  {
    question: "What is Support Copilot?",
    answer:
      "Support Copilot is an AI-assisted support workspace that helps teams triage and prioritize tickets, find relevant company knowledge, and prepare response drafts with the context operators need to review them.",
  },
  {
    question: "Does Support Copilot send AI-generated replies automatically?",
    answer:
      "No. AI-generated replies are drafts for your team to review and edit. Customer-facing responses and supported actions remain subject to the appropriate human review and approval steps.",
  },
  {
    question: "How does AI-assisted ticket triage work?",
    answer:
      "Support Copilot analyzes ticket context to suggest categories, priority, sentiment, and routing recommendations. Your support team can use those suggestions to decide what needs attention and what should happen next.",
  },
  {
    question: "Can Support Copilot use our company's own documentation?",
    answer:
      "Yes. You can add company knowledge sources so the assistant can retrieve relevant policies, guides, and documentation when helping operators understand tickets and prepare responses.",
  },
  {
    question: "Can I ask questions about a support ticket?",
    answer:
      "Yes. Ticket Chat lets operators ask questions about ticket context and use the information available to the workspace to support investigation and resolution.",
  },
];

export function FAQSection() {
  return (
    <section
      id="faq"
      className="scroll-mt-24 border-t border-[#e9e7f2] bg-white py-24 dark:border-white/10 dark:bg-[#11101a] sm:py-32"
    >
      <div className="mx-auto grid max-w-[1440px] gap-12 px-5 sm:px-8 lg:grid-cols-[0.7fr_1.3fr] lg:gap-20 lg:px-14">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#5340FE]">
            Frequently asked questions
          </p>
          <h2 className="mt-5 max-w-md text-4xl font-semibold leading-[1.08] tracking-[-0.055em] text-[#191827] dark:text-white sm:text-5xl">
            A few things worth knowing.
          </h2>
          <p className="mt-5 max-w-sm text-sm leading-7 text-[#777587] dark:text-[#aaa7bd]">
            How Support Copilot helps your team work through tickets while
            keeping customer-facing decisions in human hands.
          </p>
          <div className="sc-faq-visual" aria-hidden="true">
            <div className="sc-faq-message sc-faq-message-incoming">
              <i className="w-[88%]" />
              <i className="w-[54%]" />
            </div>
            <div className="sc-faq-message sc-faq-message-outgoing">
              <i className="w-[92%]" />
              <i className="w-[76%]" />
              <i className="w-[42%]" />
            </div>
          </div>
        </div>

        <Accordion
          type="single"
          collapsible
          className="border-t border-[#e9e7f2] dark:border-white/10"
        >
          {faqs.map(({ question, answer }, index) => (
            <AccordionItem
              key={question}
              value={`faq-${index + 1}`}
              className="border-b border-[#e9e7f2] py-2 dark:border-white/10"
            >
              <AccordionTrigger className="gap-6 py-5 text-left text-sm font-semibold text-[#252338] no-underline hover:no-underline dark:text-white sm:text-base [&_[data-slot=accordion-trigger-icon]]:mt-0.5 [&_[data-slot=accordion-trigger-icon]]:size-5 [&_[data-slot=accordion-trigger-icon]]:text-[#5340FE]">
                <span>{question}</span>
              </AccordionTrigger>
              <AccordionContent className="pb-5 pr-10 text-[13px] leading-7 text-[#777587] dark:text-[#aaa7bd] sm:text-sm">
                <p className="max-w-2xl">{answer}</p>
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </div>
    </section>
  );
}
