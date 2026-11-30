import { BrandMark } from "../shared/brand-mark";

function GmailLogo() {
  return (
    <svg viewBox="0 0 48 36" aria-hidden="true" className="h-7 w-7">
      <path
        d="M5 31V7.5a2 2 0 0 1 3.2-1.6L24 17.5 39.8 5.9A2 2 0 0 1 43 7.5V31"
        fill="none"
        stroke="#EA4335"
        strokeWidth="5.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M5 10v21"
        stroke="#4285F4"
        strokeWidth="5.5"
        strokeLinecap="round"
      />
      <path
        d="M43 10v21"
        stroke="#34A853"
        strokeWidth="5.5"
        strokeLinecap="round"
      />
      <path
        d="M5 8.5 24 23 43 8.5"
        fill="none"
        stroke="#EA4335"
        strokeWidth="5.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function SlackLogo() {
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true" className="h-7 w-7">
      <g strokeWidth="6.5" strokeLinecap="round">
        <path d="M17 5v13M5 17h13" stroke="#36C5F0" />
        <path d="M31 5v13M31 17h12" stroke="#2EB67D" />
        <path d="M43 31H30M31 31v12" stroke="#ECB22E" />
        <path d="M17 43V30M17 31H5" stroke="#E01E5A" />
      </g>
    </svg>
  );
}

function HubSpotLogo() {
  return (
    <svg
      viewBox="0 0 48 48"
      aria-hidden="true"
      className="h-7 w-7"
      fill="none"
      stroke="#FF7A59"
      strokeWidth="3.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <circle cx="23" cy="26" r="8" />
      <circle cx="11" cy="10" r="4" fill="#FF7A59" stroke="none" />
      <circle cx="39" cy="11" r="4" fill="#FF7A59" stroke="none" />
      <circle cx="38" cy="39" r="4" fill="#FF7A59" stroke="none" />
      <path d="M17 20 13 14M30 21l6-7M30 32l5 5M23 18V8" />
      <circle cx="23" cy="6" r="2.5" fill="#FF7A59" stroke="none" />
    </svg>
  );
}

function IntegrationCard({
  name,
  detail,
  children,
}: {
  name: string;
  detail: string;
  children: React.ReactNode;
}) {
  return (
    <div className="sc-integration-card">
      <span className="sc-integration-card-icon">{children}</span>
      <span className="sc-integration-card-copy">
        <strong>{name}</strong>
        <small>{detail}</small>
      </span>
      <span className="sc-integration-card-status" aria-label="Available" />
    </div>
  );
}

export function IntegrationsSection() {
  return (
    <section
      id="integrations"
      className="sc-section sc-integrations scroll-mt-24"
      aria-labelledby="integrations-heading"
    >
      <div className="sc-integrations-background" aria-hidden="true" />
      <div className="sc-integrations-layout relative z-10 mx-auto grid max-w-[1440px] items-center gap-16 px-5 sm:px-8 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,.95fr)] lg:gap-24 lg:px-14 xl:gap-28">
        <div
          className="sc-integrations-visual"
          role="img"
          aria-label="Gmail, Slack and HubSpot connected to the central workspace"
        >
          <div className="sc-integrations-glow" />

          <svg
            className="sc-integrations-artwork"
            viewBox="0 0 520 520"
            preserveAspectRatio="xMidYMid meet"
            aria-hidden="true"
          >
            {/* Concentric orbit rings */}
            <circle
              cx="260"
              cy="260"
              r="245"
              fill="none"
              stroke="rgba(255,255,255,.06)"
              strokeWidth="1"
            />
            <circle
              cx="260"
              cy="260"
              r="200"
              fill="none"
              stroke="rgba(124,108,255,.32)"
              strokeWidth="1"
            />
            <circle
              cx="260"
              cy="260"
              r="95"
              fill="none"
              stroke="rgba(255,255,255,.12)"
              strokeWidth="1"
              strokeDasharray="3 6"
            />

            {/* Dotted paths from the workspace to each integration */}
            <g
              fill="none"
              stroke="rgba(150,135,255,.62)"
              strokeWidth="1.5"
              strokeDasharray="2 7"
              strokeLinecap="round"
            >
              <line x1="260" y1="260" x2="87" y2="160" />
              <line x1="260" y1="260" x2="433" y2="160" />
              <line x1="260" y1="260" x2="260" y2="460" />
            </g>

            {/* Endpoint markers sitting directly on the dotted paths */}
            <g fill="#C4B8FF">
              <circle cx="173" cy="210" r="4" />
              <circle cx="347" cy="210" r="4" />
              <circle cx="260" cy="360" r="4" />
            </g>

            {/* Subtle orbit markers */}
            <g
              fill="rgba(255,255,255,.02)"
              stroke="rgba(255,255,255,.16)"
              strokeWidth="1"
              strokeDasharray="3 4"
            >
              <circle cx="260" cy="15" r="18" />
              <circle cx="48" cy="382" r="18" />
              <circle cx="472" cy="382" r="18" />
            </g>
          </svg>

          <div className="sc-integrations-center">
            <BrandMark size={86} />
          </div>

          <div className="sc-integrations-node sc-integrations-node-gmail">
            <IntegrationCard name="Gmail" detail="Email">
              <GmailLogo />
            </IntegrationCard>
          </div>
          <div className="sc-integrations-node sc-integrations-node-slack">
            <IntegrationCard name="Slack" detail="Team messaging">
              <SlackLogo />
            </IntegrationCard>
          </div>
          <div className="sc-integrations-node sc-integrations-node-hubspot">
            <IntegrationCard name="HubSpot" detail="CRM">
              <HubSpotLogo />
            </IntegrationCard>
          </div>
        </div>

        <div className="min-w-0 lg:pl-2">
          <p className="sc-kicker">
            <span /> Connected support ecosystem
          </p>
          <h2
            id="integrations-heading"
            className="sc-heading mt-5 max-w-[590px]"
          >
            Your tools, connected.
            <span className="sc-gradient-text block">Your team, in sync.</span>
          </h2>
          <p className="mt-7 max-w-[540px] text-[15px] leading-8 text-[#aaa7bd] sm:text-base">
            Bring customer conversations and context together. Work across the
            tools your team already uses, and keep support moving with the
            information everyone needs.
          </p>
          <p className="mt-5 max-w-[540px] text-sm leading-7 text-[#8f8ba5] sm:text-[15px]">
            Available integrations include Gmail, Slack and HubSpot, with more
            integrations on the way.
          </p>
        </div>
      </div>
    </section>
  );
}
