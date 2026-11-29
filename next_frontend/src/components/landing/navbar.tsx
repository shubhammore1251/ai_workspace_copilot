"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Menu } from "lucide-react";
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
  const [isScrolled, setIsScrolled] = useState(false);

  useEffect(() => {
    const updateScrollState = () => {
      setIsScrolled(window.scrollY > 12);
    };

    updateScrollState();
    window.addEventListener("scroll", updateScrollState, { passive: true });

    return () => {
      window.removeEventListener("scroll", updateScrollState);
    };
  }, []);

  return (
    <header
      data-scrolled={isScrolled}
      className="sc-navbar sticky top-0 z-50 border-b"
    >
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
          <span className="text-[14px] font-semibold tracking-[-0.03em] text-white">
            Support Copilot
          </span>
        </Link>

        <div className="hidden items-center gap-9 md:flex">
          {navigation.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-[13px] text-[#aaa7bd] transition-colors hover:text-white"
            >
              {item.label}
            </a>
          ))}
        </div>

        <div className="hidden items-center gap-5 sm:flex">
          <Link
            href="/login"
            className="text-[13px] font-medium text-[#d4d1e2] transition-colors hover:text-white"
          >
            Log in
          </Link>
          <Link
            href="/signup"
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#5340FE] px-4 text-[13px] font-semibold text-white shadow-[0_8px_24px_-12px_rgba(83,64,254,.85)] transition-all hover:-translate-y-0.5 hover:bg-[#4431e8]"
          >
            Get started <ArrowUpRight size={15} />
          </Link>
        </div>

        <div className="flex items-center gap-2 sm:hidden">
          <details className="relative">
            <summary
              className="grid size-10 cursor-pointer list-none place-items-center rounded-lg border border-white/15 text-white transition-colors hover:bg-white/5"
              aria-label="Open navigation"
            >
              <Menu size={19} />
            </summary>
            <div className="sc-navbar-mobile-menu absolute right-0 top-[calc(100%+12px)] z-50 w-60 rounded-xl border p-2 shadow-2xl">
              {navigation.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  className="block rounded-lg px-3 py-3 text-sm text-[#d4d1e2] transition-colors hover:bg-white/5 hover:text-white"
                >
                  {item.label}
                </a>
              ))}
              <div className="my-1 border-t border-white/10" />
              <Link
                href="/login"
                className="block px-3 py-3 text-sm text-[#d4d1e2] transition-colors hover:text-white"
              >
                Log in
              </Link>
              <Link
                href="/signup"
                className="block rounded-lg bg-[#5340FE] px-3 py-3 text-sm font-semibold text-white"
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
