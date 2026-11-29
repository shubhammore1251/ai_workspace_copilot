import Link from "next/link";
import { CurrentYear } from "../current-year";
import { BrandMark } from "../shared/brand-mark";

export function Footer() {
  return (
    <footer className="border-t border-[#e9e7f2] bg-white dark:border-white/10 dark:bg-[#11101a]">
      <div className="mx-auto grid max-w-[1440px] gap-12 px-5 py-14 sm:px-8 md:grid-cols-[2fr_1fr_1fr] lg:px-14">
        <div>
          <Link href="/" className="inline-flex items-center gap-3">
            <BrandMark size={36} className="shrink-0 rounded-lg" />
            <span className="text-sm font-semibold tracking-[-0.03em] text-[#191827] dark:text-white">
              Support Copilot
            </span>
          </Link>
          <p className="mt-5 max-w-xs text-[13px] leading-7 text-[#858296] dark:text-[#aaa7bd]">
            AI-assisted ticket triage and resolution support, built to keep
            people in control of every customer response.
          </p>
        </div>
        <FooterColumn
          title="Product"
          links={[
            { label: "Who we help", href: "#who-we-help" },
            { label: "Integrations", href: "#integrations" },
            { label: "Capabilities", href: "#capabilities" },
            { label: "How it works", href: "#workflow" },
            { label: "Human review", href: "#security" },
            { label: "FAQ", href: "#faq" },
          ]}
        />
        <FooterColumn
          title="Account"
          links={[
            { label: "Log in", href: "/login" },
            { label: "Get started", href: "/signup" },
          ]}
        />
      </div>
      <div className="border-t border-[#e9e7f2] dark:border-white/10">
        <div className="mx-auto flex max-w-[1440px] flex-col gap-2 px-5 py-5 text-[11px] text-[#9692a5] sm:flex-row sm:items-center sm:justify-between sm:px-8 lg:px-14">
          <span>
            © <CurrentYear /> Support Copilot
          </span>
          <p>AI-assisted support. Human-approved responses.</p>
        </div>
      </div>
    </footer>
  );
}

function FooterColumn({
  title,
  links,
}: {
  title: string;
  links: { label: string; href: string }[];
}) {
  return (
    <div>
      <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-[#454257] dark:text-[#d4d1e2]">
        {title}
      </h3>
      <ul className="mt-5 space-y-4">
        {links.map((link) => (
          <li key={link.label}>
            <Link
              href={link.href}
              className="text-[13px] text-[#858296] transition-colors hover:text-[#5340FE] dark:text-[#aaa7bd]"
            >
              {link.label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
