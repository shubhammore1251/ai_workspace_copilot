import Link from "next/link";
import { ArrowRight, Check, Headset } from "lucide-react";
import { ProductPreview } from "./product-preview";

export function HeroSection() {
  return (
    <section className="relative isolate overflow-hidden bg-[#fbfaff] dark:bg-[#11101a] before:pointer-events-none before:absolute before:-right-40 before:-top-40 before:-z-10 before:size-[34rem] before:rounded-full before:bg-[#5340FE]/10 before:blur-[110px] after:pointer-events-none after:absolute after:-bottom-56 after:left-[28%] after:-z-10 after:size-[26rem] after:rounded-full after:bg-[#8a7cff]/10 after:blur-[110px]">
      <div className="mx-auto grid max-w-[1440px] items-center gap-14 px-5 pb-24 pt-20 sm:px-8 sm:pb-28 sm:pt-24 lg:grid-cols-[0.88fr_1.12fr] lg:gap-16 lg:px-14 lg:py-32">
        <div className="relative z-10 max-w-[590px]">
          <div className="inline-flex items-center gap-2 border-l-2 border-[#5340FE] bg-[#f0eeff] px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#5340FE] dark:bg-[#5340FE]/10 dark:text-[#b7aaff]">
            <Headset size={13} /> AI-assisted support operations
          </div>
          <h1 className="mt-8 text-[clamp(2.8rem,5.2vw,5.1rem)] font-semibold leading-[1.04] tracking-[-0.065em] text-[#191827] dark:text-white">
            Turn every support ticket into{" "}
            <span className="text-[#5340FE]">a clearer next step.</span>
          </h1>
          <p className="mt-7 max-w-[510px] text-[15px] leading-8 text-[#777587] dark:text-[#aaa7bd]">
            Bring incoming requests into one workflow. Understand ticket priority,
            retrieve relevant business knowledge, and prepare context-aware
            response drafts for your team to review.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <Link
              href="/signup"
              className="inline-flex h-12 items-center gap-3 rounded-md bg-[#5340FE] px-6 text-sm font-semibold text-white shadow-[0_10px_30px_-14px_rgba(83,64,254,0.8)] transition-all hover:-translate-y-0.5 hover:bg-[#4431e8]"
            >
              Get started <ArrowRight size={16} />
            </Link>
            <a
              href="#workflow"
              className="inline-flex h-12 items-center gap-2 rounded-md border border-[#dedbe9] bg-white/80 px-5 text-sm font-medium text-[#454257] transition-colors hover:border-[#5340FE] hover:text-[#5340FE] dark:border-white/15 dark:bg-white/[0.03] dark:text-[#d4d1e2]"
            >
              See how it works
            </a>
          </div>
          <div className="mt-8 flex flex-wrap gap-x-6 gap-y-3 text-xs text-[#777587] dark:text-[#aaa7bd]">
            {["Grounded response drafts", "Human-reviewed decisions"].map(
              (item) => (
                <span key={item} className="inline-flex items-center gap-2">
                  <Check size={14} className="text-[#5340FE]" />
                  {item}
                </span>
              ),
            )}
          </div>
        </div>
        <div className="lg:translate-x-3">
          <ProductPreview />
        </div>
      </div>
      <div className="h-px bg-[#e9e7f2] dark:bg-white/10" />
    </section>
  );
}
