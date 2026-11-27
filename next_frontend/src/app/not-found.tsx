import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Compass,
  House,
  Search,
  Sparkles,
} from "lucide-react";
import { BrandMark } from "@/components/shared/brand-mark";

export default function NotFound() {
  return (
    <main className="relative isolate flex min-h-screen flex-col overflow-hidden bg-background">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 overflow-hidden"
      >
        <div className="absolute left-1/2 top-[-22rem] size-[46rem] -translate-x-1/2 rounded-full bg-primary/[0.08] blur-3xl" />
        <div className="absolute bottom-[-18rem] right-[-10rem] size-[34rem] rounded-full bg-primary/[0.06] blur-3xl" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,hsl(var(--border)/0.28)_1px,transparent_1px),linear-gradient(to_bottom,hsl(var(--border)/0.28)_1px,transparent_1px)] bg-[size:56px_56px] [mask-image:radial-gradient(ellipse_at_center,black_10%,transparent_72%)]" />
      </div>

      <header className="mx-auto flex w-full max-w-7xl items-center justify-between px-5 py-6 sm:px-8">
        <Link href="/" className="inline-flex items-center gap-3">
          <BrandMark size={38} className="rounded-xl shadow-sm" />
          <span className="text-base font-semibold tracking-tight">
            Support Copilot
          </span>
        </Link>
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-full border border-border/80 bg-card/70 px-4 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
        >
          <ArrowLeft className="size-4" />
          Back to home
        </Link>
      </header>

      <section className="mx-auto flex w-full max-w-4xl flex-1 flex-col items-center justify-center px-5 pb-20 pt-8 text-center sm:px-8">
        <div className="relative mb-9 flex h-52 w-64 items-center justify-center sm:h-60 sm:w-80">
          <div className="absolute size-44 rounded-full border border-primary/15 sm:size-52" />
          <div className="absolute size-36 rounded-full border border-dashed border-primary/25 sm:size-44" />
          <div className="relative flex size-28 rotate-[-8deg] items-center justify-center rounded-[2rem] border border-primary/20 bg-card shadow-2xl shadow-primary/10 sm:size-32">
            <Compass
              className="size-14 text-primary sm:size-16"
              strokeWidth={1.35}
            />
            <span className="absolute -right-3 -top-3 flex size-10 items-center justify-center rounded-2xl border border-border bg-background shadow-lg">
              <Search className="size-4 text-muted-foreground" />
            </span>
          </div>
          <span className="absolute left-5 top-8 size-2 rounded-full bg-primary/50" />
          <span className="absolute bottom-7 right-7 size-3 rounded-full bg-primary/30" />
          <span className="absolute right-8 top-7 rounded-full border border-primary/20 bg-primary/5 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-primary">
            Lost route
          </span>
        </div>

        <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/[0.06] px-3 py-1.5 text-xs font-semibold text-primary">
          <Sparkles className="size-3.5" />
          Nothing to see here
        </div>
        <p className="mt-5 text-[clamp(5rem,15vw,9rem)] font-semibold leading-[0.82] tracking-[-0.09em] text-foreground">
          404
        </p>
        <h1 className="mt-7 text-2xl font-semibold tracking-tight sm:text-3xl">
          This page took a wrong turn.
        </h1>
        <p className="mt-3 max-w-md text-sm leading-7 text-muted-foreground sm:text-base">
          The page you’re looking for doesn’t exist, may have moved, or the
          address might be incorrect. Let’s get you back on track.
        </p>

        <div className="mt-8 flex w-full flex-col justify-center gap-3 sm:w-auto sm:flex-row">
          <Link
            href="/dashboard"
            className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-sm font-semibold text-primary-foreground shadow-lg shadow-primary/20 transition-all hover:-translate-y-0.5 hover:shadow-xl hover:shadow-primary/25"
          >
            <House className="size-4" />
            Back to dashboard
            <ArrowRight className="ml-1 size-4" />
          </Link>
          <Link
            href="/inbox"
            className="inline-flex h-11 items-center justify-center gap-2 rounded-lg border border-border bg-card px-5 text-sm font-semibold transition-colors hover:bg-accent"
          >
            Open inbox
          </Link>
        </div>

        <p className="mt-10 text-xs text-muted-foreground">
          Error code <span className="font-mono font-medium">404</span>
          <span className="mx-2 text-border">•</span>
          Support Copilot
        </p>
      </section>
    </main>
  );
}
