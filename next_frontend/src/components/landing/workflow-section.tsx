import React from "react";

import {
  Check,
  CheckCircle2,
  FileText,
  MessageSquare,
  Sparkle,
  Tag,
} from "lucide-react";

const steps = [
  {
    number: "01",
    title: "Ticket comes in",
    detail: "One place to review incoming requests.",
    tag: "INTAKE",
    status: "New ticket",
  },
  {
    number: "02",
    title: "AI adds context",
    detail: "Triage, priority and relevant knowledge.",
    tag: "AI-ASSISTED",
    status: "Context gathered",
  },
  {
    number: "03",
    title: "Your team reviews",
    detail: "Edit, approve and own the response.",
    tag: "HUMAN REVIEW",
    status: "Awaiting your approval",
  },
];

function TicketIntakeIllustration() {
  return (
    <div className="sc-workflow-art sc-workflow-art-intake" aria-hidden="true">
      <div className="sc-workflow-ticket sc-workflow-ticket-back">
        <span className="sc-workflow-avatar" />
        <span className="sc-workflow-skeleton">
          <i className="w-1/2" />
          <i className="w-4/5" />
        </span>
      </div>
      <div className="sc-workflow-ticket sc-workflow-ticket-front">
        <span className="sc-workflow-avatar" />
        <span className="sc-workflow-skeleton">
          <i className="w-3/5" />
          <i className="w-full" />
          <i className="w-2/3" />
        </span>
        <svg className="sc-workflow-mail-mark" viewBox="0 0 24 24" aria-label="Email" role="img">
          <path d="M3.5 18V6.5l8.5 6.2 8.5-6.2V18" fill="none" stroke="#EA4335" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M3.5 7v11" stroke="#4285F4" strokeWidth="2.4" strokeLinecap="round" />
          <path d="M20.5 7v11" stroke="#34A853" strokeWidth="2.4" strokeLinecap="round" />
        </svg>
      </div>
      {/* <span className="sc-workflow-art-glint" /> */}
    </div>
  );
}

function ContextIllustration() {
  return (
    <div className="sc-workflow-art sc-workflow-art-context" aria-hidden="true">
      <svg
        className="sc-workflow-art-connectors sc-workflow-art-connectors-desktop"
        viewBox="0 0 300 190"
        preserveAspectRatio="xMidYMid meet"
      >
        <circle className="sc-workflow-orbit-ring" cx="150" cy="84" r="58" />
        <circle className="sc-workflow-orbit-ring sc-workflow-orbit-ring-outer" cx="150" cy="84" r="94" />
        <path className="sc-workflow-orbit-link" d="M46 34L150 84" />
        <path className="sc-workflow-orbit-link" d="M254 34L150 84" />
        <path className="sc-workflow-orbit-link sc-workflow-orbit-link-bottom" d="M150 160L150 84" />
        <g className="sc-workflow-orbit-points">
          <circle cx="98" cy="59" r="3" />
          <circle cx="202" cy="59" r="3" />
          <circle cx="150" cy="122" r="3" />
        </g>
        <g className="sc-workflow-orbit-sparkles">
          <path d="M84 130l1.6 4.4 4.4 1.6-4.4 1.6L84 142l-1.6-4.4-4.4-1.6 4.4-1.6z" />
          <path d="M222 118l1.2 3.3 3.3 1.2-3.3 1.2-1.2 3.3-1.2-3.3-3.3-1.2 3.3-1.2z" />
          <circle cx="214" cy="70" r="1.6" />
          <circle cx="72" cy="78" r="1.6" />
        </g>
      </svg>

      <svg
        className="sc-workflow-art-connectors sc-workflow-art-connectors-mobile"
        viewBox="0 0 300 190"
        preserveAspectRatio="none"
      >
        <circle className="sc-workflow-orbit-ring" cx="150" cy="84" r="58" />
        <circle className="sc-workflow-orbit-ring sc-workflow-orbit-ring-outer" cx="150" cy="84" r="94" />
        <path className="sc-workflow-orbit-link" d="M37 34L150 84" />
        <path className="sc-workflow-orbit-link" d="M263 34L150 84" />
        <path className="sc-workflow-orbit-link sc-workflow-orbit-link-bottom" d="M150 156L150 84" />
        <g className="sc-workflow-orbit-points">
          <circle cx="99" cy="61" r="3" />
          <circle cx="201" cy="61" r="3" />
          <circle cx="150" cy="122" r="3" />
        </g>
        <g className="sc-workflow-orbit-sparkles">
          <path d="M84 130l1.6 4.4 4.4 1.6-4.4 1.6L84 142l-1.6-4.4-4.4-1.6 4.4-1.6z" />
          <path d="M222 118l1.2 3.3 3.3 1.2-3.3 1.2-1.2 3.3-1.2-3.3-3.3-1.2 3.3-1.2z" />
          <circle cx="214" cy="70" r="1.6" />
          <circle cx="72" cy="78" r="1.6" />
        </g>
      </svg>

      <span className="sc-workflow-context-chip sc-workflow-context-chip-left">
        <Tag size={19} />
      </span>
      <span className="sc-workflow-context-chip sc-workflow-context-chip-right">
        <FileText size={19} />
      </span>
      <span className="sc-workflow-context-chip sc-workflow-context-chip-bottom">
        <MessageSquare size={19} />
      </span>
      <span className="sc-workflow-ai-core">
        <Sparkle size={36} fill="currentColor" />
      </span>
    </div>
  );
}

function ReviewIllustration() {
  return (
    <div className="sc-workflow-art sc-workflow-art-review" aria-hidden="true">
      <div className="sc-workflow-draft">
        <div className="flex items-center gap-3">
          <span className="sc-workflow-avatar" />
          <span className="sc-workflow-skeleton flex-1">
            <i className="w-2/5" />
          </span>
          <span className="sc-workflow-draft-label">Draft</span>
        </div>
        <span className="sc-workflow-skeleton mt-5 block"><i className="w-full" /><i className="w-11/12" /><i className="w-3/5" /></span>
        <span className="sc-workflow-approved"><Check size={19} strokeWidth={3} /></span>
      </div>
    </div>
  );
}

function StepIllustration({ index }: { index: number }) {
  if (index === 0) return <TicketIntakeIllustration />;
  if (index === 1) return <ContextIllustration />;
  return <ReviewIllustration />;
}

function WorkflowConnector({ direction }: { direction: "down" | "up" }) {
  const path =
    direction === "down"
      ? "M0 150 C54 150 66 265 120 265"
      : "M0 265 C54 265 66 150 120 150";

  return (
    <div className={`sc-journey-connector is-${direction}`} aria-hidden="true">
      <svg viewBox="0 0 120 420" preserveAspectRatio="none">
        <defs>
          <marker
            id={`workflow-arrow-${direction}`}
            markerWidth="7"
            markerHeight="7"
            refX="5.5"
            refY="3.5"
            orient="auto"
            markerUnits="userSpaceOnUse"
          >
            <path d="M0 0L7 3.5L0 7Z" fill="#A99BFF" />
          </marker>
        </defs>
        <path
          className="sc-journey-connector-path"
          d={path}
          markerEnd={`url(#workflow-arrow-${direction})`}
        />
        <circle className="sc-journey-connector-start" cx="3" cy={direction === "down" ? "150" : "265"} r="4.5" />
        <circle className="sc-journey-connector-end" cx="116" cy={direction === "down" ? "265" : "150"} r="5" />
      </svg>
    </div>
  );
}

export function WorkflowSection() {
  return (
    <section id="workflow" className="sc-section sc-workflow scroll-mt-24">
      <div className="mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-14">
        <div className="grid gap-8 md:grid-cols-[1fr_.75fr] md:items-end">
          <div>
            <p className="sc-kicker"><span /> From intake to response</p>
            <h2 className="sc-heading mt-5 max-w-[600px]">
              A clearer path to <span className="sc-gradient-text">ticket resolution.</span>
            </h2>
          </div>
          <p className="max-w-[440px] text-sm leading-8 text-[#777587] dark:text-[#aaa7bd] md:justify-self-end">
            AI helps gather context and prepare the next step. Your support
            operators stay responsible for the customer conversation.
          </p>
        </div>

        <div className="sc-journey sc-journey-grid mt-12">
          {steps.map(({ number, title, detail, tag, status }, index) => (
            <React.Fragment key={number}>
              <article className={`sc-journey-step${index === 1 ? " sc-journey-step-featured" : ""}`}>
                <StepIllustration index={index} />
                <div className="sc-journey-copy">
                  <div className="flex items-center justify-between">
                    <span className="sc-capability-index">{number} · {tag}</span>
                    {index === 1 && <span className="sc-workflow-ai-badge">AI</span>}
                  </div>
                  <h3 className="mt-3 text-xl font-semibold tracking-[-.04em] text-[#252338] dark:text-white">{title}</h3>
                  <p className="mt-2 max-w-[270px] text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">{detail}</p>
                  <div className={`sc-journey-context ${index === 2 ? "is-review" : ""}`}>
                    <span className={`sc-context-dot ${index === 2 ? "is-pending" : ""}`} />
                    <span>{status}</span>
                    {index === 1 && <CheckCircle2 size={13} className="ml-auto text-emerald-400" />}
                  </div>
                </div>
              </article>
              {index < 2 && <WorkflowConnector direction={index === 0 ? "down" : "up"} />}
            </React.Fragment>
          ))}
        </div>
      </div>
    </section>
  );
}