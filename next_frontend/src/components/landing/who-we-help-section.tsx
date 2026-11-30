import { ArrowUpRight, Building2, Headset, ShoppingBag } from "lucide-react";

const audiences = [
  {
    icon: ShoppingBag,
    number: "01",
    title: "E-commerce & D2C",
    description: "Orders, delivery, payments, returns and refunds.",
  },
  {
    icon: Building2,
    number: "02",
    title: "Online services",
    description: "Account access, subscriptions and product questions.",
  },
  {
    icon: Headset,
    number: "03",
    title: "Growing support teams",
    description: "Shared visibility, prioritization and reviewed responses.",
  },
];

export function WhoWeHelpSection() {
  return (
    <section
      id="who-we-help"
      className="sc-section sc-audience sc-about-chapter scroll-mt-24"
    >
      <div className="sc-about-grid" aria-hidden="true" />
      <svg
        className="sc-about-waves"
        viewBox="0 0 760 460"
        fill="none"
        aria-hidden="true"
      >
        <defs>
          <linearGradient
            id="about-wave-gradient"
            x1="0"
            y1="0"
            x2="760"
            y2="0"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0" stopColor="#7968ff" stopOpacity="0" />
            <stop offset=".52" stopColor="#8b7cff" stopOpacity=".5" />
            <stop offset="1" stopColor="#c4b8ff" stopOpacity=".18" />
          </linearGradient>
        </defs>
        <g stroke="url(#about-wave-gradient)" strokeWidth="1.2">
          <path d="M0 330C160 330 200 110 380 140S600 300 760 90" />
          <path
            d="M0 346C160 346 200 126 380 156S600 316 760 106"
            opacity=".8"
          />
          <path
            d="M0 362C160 362 200 142 380 172S600 332 760 122"
            opacity=".62"
          />
          <path
            d="M0 378C160 378 200 158 380 188S600 348 760 138"
            opacity=".46"
          />
          <path
            d="M0 394C160 394 200 174 380 204S600 364 760 154"
            opacity=".32"
          />
        </g>
      </svg>
      <div className="relative z-10 mx-auto max-w-[1280px] px-5 sm:px-8 lg:px-14">
        <div className="grid gap-8 border-b border-[#e9e7f2] pb-12 dark:border-white/10 lg:grid-cols-[.95fr_1.05fr] lg:items-end">
          <div>
            <p className="sc-kicker">
              <span /> About Support Copilot
            </p>
            <h2 className="sc-heading mt-5 max-w-[570px]">
              Support that keeps up as
              <span className="sc-gradient-text block">
                your business grows.
              </span>
            </h2>
          </div>
          <p className="max-w-[570px] text-sm leading-8 text-[#777587] dark:text-[#aaa7bd] lg:justify-self-end">
            One workspace to understand incoming requests, find relevant
            business knowledge and prepare thoughtful responses—with your team
            making the customer-facing decisions.
          </p>
        </div>
        <div className="mt-10 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="sc-kicker">
              <span /> Who we help
            </p>
            <h3 className="mt-3 text-2xl font-semibold tracking-[-0.05em] text-[#191827] dark:text-white sm:text-3xl">
              Built for real support operations.
            </h3>
          </div>
          <a
            href="#workflow"
            className="inline-flex items-center gap-2 text-sm font-semibold text-[#5340FE] hover:text-[#4431e8] dark:text-[#a99eff]"
          >
            See how it works <ArrowUpRight size={15} />
          </a>
        </div>
        <div className="mt-7 grid gap-3 md:grid-cols-3">
          {audiences.map(({ icon: Icon, number, title, description }) => (
            <article key={number} className="sc-audience-card">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-medium tabular-nums text-[#a09bad]">
                  /{number}
                </span>
                <span className="grid size-10 place-items-center rounded-xl bg-[#f0eeff] text-[#5340FE] dark:bg-[#5340FE]/15 dark:text-[#a99eff]">
                  <Icon size={19} />
                </span>
              </div>
              <h4 className="mt-8 text-lg font-semibold tracking-[-0.035em] text-[#252338] dark:text-white">
                {title}
              </h4>
              <p className="mt-2 max-w-[290px] text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
                {description}
              </p>
              <div className="sc-card-accent" />
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
