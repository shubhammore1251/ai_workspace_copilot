import Link from "next/link";
import { ArrowUpRight, Check, Headset, Sparkles } from "lucide-react";
import { ProductPreview } from "./product-preview";

export function HeroSection() {
  return (
    <section className="sc-hero relative isolate overflow-hidden bg-[#fbfaff] dark:bg-[#11101a]">
      <div className="sc-hero-glow sc-hero-glow-one" aria-hidden="true" />
      <div className="sc-hero-glow sc-hero-glow-two" aria-hidden="true" />
      <div className="sc-hero-ticket-layer" aria-hidden="true">
        {[
          {
            id: "TKT-2041",
            title: "Order hasn’t arrived",
            priority: "Urgent",
            tone: "urgent",
            position: "one",
          },
          {
            id: "TKT-2042",
            title: "Duplicate charge",
            priority: "High",
            tone: "high",
            position: "two",
          },
          {
            id: "TKT-2043",
            title: "Reset my password",
            priority: "Normal",
            tone: "normal",
            position: "three",
          },
          {
            id: "TKT-2044",
            title: "Refund not received",
            priority: "High",
            tone: "high",
            position: "four",
          },
          {
            id: "TKT-2045",
            title: "Change subscription",
            priority: "Normal",
            tone: "normal",
            position: "five",
          },
          {
            id: "TKT-2046",
            title: "Can’t sign in",
            priority: "Urgent",
            tone: "urgent",
            position: "six",
          },
        ].map((ticket) => (
          <div
            key={ticket.id}
            className={`sc-hero-ticket sc-hero-ticket-${ticket.position}`}
          >
            <div className="sc-hero-ticket-meta">
              <span>{ticket.id}</span>
              <span className={`sc-hero-ticket-priority is-${ticket.tone}`}>
                <i /> {ticket.priority}
              </span>
            </div>
            <strong>{ticket.title}</strong>
            <span className="sc-hero-ticket-line w-[82%]" />
            <span className="sc-hero-ticket-line w-[56%]" />
          </div>
        ))}
      </div>
      <div className="relative mx-auto max-w-[1440px] px-5 pb-20 pt-16 sm:px-8 sm:pb-24 sm:pt-20 lg:px-14 lg:pt-24">
        <div className="mx-auto max-w-[900px] text-center">
          <div className="sc-eyebrow mx-auto">
            <span className="grid size-6 place-items-center rounded-full bg-[#5340FE]/10 text-[#5340FE] dark:bg-[#7968ff]/15 dark:text-[#a99eff]">
              <Headset size={13} />
            </span>
            AI-assisted support operations
          </div>
          <h1 className="mx-auto mt-7 max-w-[920px] text-[clamp(2.8rem,6.4vw,5.9rem)] font-semibold leading-[0.99] tracking-[-0.075em] text-[#191827] dark:text-white">
            Every ticket deserves
            <span className="sc-gradient-text block">a clearer next step.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-[620px] text-[15px] leading-7 text-[#777587] dark:text-[#aaa7bd] sm:text-base sm:leading-8">
            Bring support requests, business knowledge and team decisions into
            one workspace. Let AI add context while your people stay in control.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link
              href="/signup"
              className="group inline-flex h-12 items-center gap-3 rounded-lg bg-[#5340FE] px-6 text-sm font-semibold text-white shadow-[0_12px_34px_-16px_rgba(83,64,254,.8)] transition-all hover:-translate-y-0.5 hover:bg-[#4431e8]"
            >
              Get started{" "}
              <ArrowUpRight
                size={16}
                className="transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
              />
            </Link>
            <a
              href="#workflow"
              className="inline-flex h-12 items-center gap-2 rounded-lg border border-[#dedbe9] bg-white/75 px-5 text-sm font-medium text-[#454257] transition-colors hover:border-[#5340FE] hover:text-[#5340FE] dark:border-white/15 dark:bg-white/[0.03] dark:text-[#d4d1e2]"
            >
              Explore the workflow
            </a>
          </div>
          <div className="mt-7 flex flex-wrap justify-center gap-x-6 gap-y-2 text-xs text-[#777587] dark:text-[#aaa7bd]">
            {[
              "Grounded response drafts",
              "Human-reviewed decisions",
              "Connected support tools",
            ].map((item) => (
              <span key={item} className="inline-flex items-center gap-2">
                <Check size={13} className="text-[#5340FE]" /> {item}
              </span>
            ))}
          </div>
        </div>
        <div className="relative mx-auto mt-14 max-w-[1120px] sm:mt-16">
          <div className="sc-preview-halo" aria-hidden="true" />
          <div className="relative z-10">
            <ProductPreview />
          </div>
          <div className="sc-float-note sc-float-note-left hidden md:flex">
            <span className="grid size-8 place-items-center rounded-lg bg-[#f0eeff] text-[#5340FE] dark:bg-[#5340FE]/15">
              <Sparkles size={15} />
            </span>
            <span>
              <strong>AI-assisted triage</strong>
              <small>Context before action</small>
            </span>
          </div>
          <div className="sc-float-note sc-float-note-right hidden md:flex">
            <span className="sc-status-dot" />
            <span>
              <strong>Human review</strong>
              <small>Approval stays with your team</small>
            </span>
          </div>
        </div>
      </div>
      <div className="h-px bg-[#e9e7f2] dark:bg-white/10" />
    </section>
  );
}
