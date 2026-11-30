import Link from "next/link";
import { ArrowUpRight, Menu, Headset } from "lucide-react";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { BrandMark } from "../shared/brand-mark";

const navigation = [
  { label: "Who we help", href: "#who-we-help" },
  { label: "Integrations", href: "#integrations" },
  { label: "Capabilities", href: "#capabilities" },
  { label: "How it works", href: "#workflow" },
  { label: "Human review", href: "#security" },
  { label: "FAQ", href: "#faq" },
];

export function Navbar() {
  return (
    <header className="sticky top-0 z-50 border-b border-[#e9e7f2] bg-white/95 backdrop-blur-md dark:border-white/10 dark:bg-[#11101a]/95">
      <nav
        className="mx-auto flex h-[72px] max-w-[1440px] items-center justify-between px-5 sm:px-8 lg:px-14"
        aria-label="Main navigation"
      >
        <Link
          href="/"
          className="flex shrink-0 items-center gap-3"
          aria-label="Support Copilot home"
        >
          <BrandMark size={36} className="shrink-0 rounded-lg" />
          <span className="text-[14px] font-semibold tracking-[-0.03em] text-[#191827] dark:text-white">
            Support Copilot
          </span>
        </Link>
        <div className="hidden items-center gap-9 md:flex">
          {navigation.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-[13px] text-[#777587] transition-colors hover:text-[#5340FE] dark:text-[#aaa7bd]"
            >
              {item.label}
            </a>
          ))}
        </div>
        <div className="hidden items-center gap-5 sm:flex">
          <ThemeToggle />
          <Link
            href="/login"
            className="text-[13px] font-medium text-[#454257] transition-colors hover:text-[#5340FE] dark:text-[#d4d1e2]"
          >
            Log in
          </Link>
          <Link
            href="/signup"
            className="inline-flex h-10 items-center gap-2 bg-[#5340FE] px-4 text-[13px] font-semibold text-white transition-colors hover:bg-[#4431e8]"
          >
            Get started <ArrowUpRight size={15} />
          </Link>
        </div>
        <div className="flex items-center gap-2 sm:hidden">
          <ThemeToggle />
          <details className="relative">
            <summary
              className="grid size-10 cursor-pointer list-none place-items-center border border-[#e9e7f2] text-[#454257] dark:border-white/15 dark:text-white"
              aria-label="Open navigation"
            >
              <Menu size={19} />
            </summary>
            <div className="absolute right-0 top-[calc(100%+12px)] z-50 w-60 border border-[#e9e7f2] bg-white p-2 shadow-xl dark:border-white/10 dark:bg-[#191827]">
              {navigation.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  className="block px-3 py-3 text-sm text-[#555268] transition-colors hover:bg-[#f3f1ff] hover:text-[#5340FE] dark:text-[#d4d1e2] dark:hover:bg-white/5"
                >
                  {item.label}
                </a>
              ))}
              <div className="my-1 border-t border-[#e9e7f2] dark:border-white/10" />
              <Link
                href="/login"
                className="block px-3 py-3 text-sm text-[#555268] dark:text-[#d4d1e2]"
              >
                Log in
              </Link>
              <Link
                href="/signup"
                className="block bg-[#5340FE] px-3 py-3 text-sm font-semibold text-white"
              >
                Get started
              </Link>
            </div>
          </details>
        </div>
      </nav>
    </header>
  );
}
