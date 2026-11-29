import Link from "next/link";
import { ArrowUpRight, MoveUpRight } from "lucide-react";

export function CTASection() {
  return (
    <section className="sc-cta-section border-y border-[#e8e6ef] bg-[#f8f7fc] py-24 dark:border-white/10 dark:bg-[#11101a] sm:py-32">
      <div className="mx-auto grid max-w-[1440px] items-center gap-12 px-5 sm:px-8 lg:grid-cols-[1fr_auto] lg:px-14">
        <div className="max-w-[760px]">
          <div className="mb-8 flex items-center gap-3">
            <span className="h-px w-8 bg-[#5340FE]" />
            <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[#5340FE]">
              A better support workflow
            </span>
          </div>
          <h2 className="text-[clamp(2.8rem,5.5vw,5.2rem)] font-semibold leading-[1.04] tracking-[-0.065em] text-[#191827] dark:text-white">
            Give every ticket
            <br className="hidden sm:block" /> a clearer{" "}
            <span className="text-[#5340FE]">next step.</span>
          </h2>
          <p className="mt-7 max-w-[490px] text-sm leading-7 text-[#777587] dark:text-[#aaa7bd] sm:text-base sm:leading-8">
            Help your support team triage with context, find trusted answers and
            prepare thoughtful customer responses.
          </p>
        </div>
        <div className="flex flex-col items-start gap-5 lg:min-w-[220px] lg:items-stretch lg:border-l lg:border-[#e3e0ed] lg:py-5 lg:pl-10 dark:lg:border-white/10">
          <Link
            href="/signup"
            className="group inline-flex h-[52px] items-center justify-between gap-8 bg-[#5340FE] px-6 text-sm font-semibold text-white transition-colors hover:bg-[#4431e8]"
          >
            Get started{" "}
            <ArrowUpRight
              size={17}
              className="transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
            />
          </Link>
          <Link
            href="/login"
            className="group inline-flex items-center gap-2 text-sm font-medium text-[#777587] transition-colors hover:text-[#5340FE] dark:text-[#aaa7bd] dark:hover:text-[#a99eff]"
          >
            Already have an account?{" "}
            <span className="text-[#5340FE]">Log in</span>
            <MoveUpRight size={13} />
          </Link>
        </div>
      </div>
    </section>
  );
}
