import Link from "next/link";
import { ArrowLeft, ArrowRight, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { CurrentYear } from "./current-year";

type AuthLayoutProps = {
  eyebrow: string;
  title: string;
  description: string;
  children: ReactNode;
  footerNote?: string;
  headerAction?: ReactNode;
};

export function AuthLayout({
  eyebrow,
  title,
  description,
  children,
  footerNote,
  headerAction,
}: AuthLayoutProps) {
  return (
    <main className="relative flex min-h-screen overflow-hidden bg-background">
      <section className="relative hidden w-1/2 flex-col justify-between overflow-hidden border-r border-border bg-muted/30 p-12 lg:flex xl:p-16">
        <div
          aria-hidden="true"
          className="absolute -right-32 top-1/3 size-[420px] rotate-45 border border-primary/10"
        />
        <div
          aria-hidden="true"
          className="absolute -right-20 top-[38%] size-[300px] rotate-45 border border-primary/10"
        />
        <Link
          href="/"
          aria-label="Support Copilot home"
          className="relative z-10 inline-flex w-fit items-center gap-3"
        >
          <span className="grid size-10 place-items-center rounded-xl bg-primary text-lg font-bold text-primary-foreground">
            S
          </span>
          <span className="text-lg font-semibold tracking-tight">
            Support Copilot
          </span>
        </Link>
        <div className="relative z-10 max-w-xl">
          <div className="mb-7 flex items-center gap-3">
            <span className="h-px w-8 bg-primary" />
            <span className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
              AI-powered customer support
            </span>
          </div>
          <h1 className="text-5xl font-semibold leading-[1.12] tracking-[-0.055em] xl:text-6xl">
            Resolve support tickets{" "}
            <span className="text-primary">with greater clarity.</span>
          </h1>
          <p className="mt-7 max-w-md text-base leading-8 text-muted-foreground">
            Triage incoming tickets, find relevant help-center knowledge, and
            prepare accurate responses with AI assistance and human oversight.
          </p>
          <div className="mt-12 flex items-center gap-3 text-sm text-muted-foreground">
            <ShieldCheck className="size-5 text-primary" />
            <span>Your team stays in control of every customer response.</span>
          </div>
        </div>
        <div className="relative z-10 flex items-center justify-between text-xs text-muted-foreground">
          <span>Support Copilot</span>
          <span>AI-assisted support. Human-reviewed responses.</span>
        </div>
      </section>

      <section className="relative flex min-h-screen w-full flex-col lg:w-1/2">
        <header className="flex h-20 items-center justify-between px-5 sm:px-8 lg:justify-end lg:px-12">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground lg:hidden"
          >
            <ArrowLeft className="size-4" /> Back to home
          </Link>
          {headerAction ?? <span />}
        </header>
        <div className="flex flex-1 items-center justify-center px-5 pb-12 sm:px-8 lg:px-12">
          <div className="w-full max-w-[420px]">
            <div className="mb-9 lg:hidden">
              <Link href="/" className="inline-flex items-center gap-3">
                <span className="grid size-10 place-items-center rounded-xl bg-primary text-lg font-bold text-primary-foreground">
                  S
                </span>
                <span className="text-lg font-semibold tracking-tight">
                  Support Copilot
                </span>
              </Link>
            </div>
            <div className="mb-8">
              <p className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-primary">
                {eyebrow}
              </p>
              <h2 className="text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">
                {title}
              </h2>
              <p className="mt-3 text-sm leading-6 text-muted-foreground">
                {description}
              </p>
            </div>
            {children}
            {footerNote && (
              <p className="mt-8 text-center text-xs leading-5 text-muted-foreground">
                {footerNote}
              </p>
            )}
          </div>
        </div>
        <footer className="flex items-center justify-between px-5 py-6 text-xs text-muted-foreground sm:px-8 lg:px-12">
          <span>
            © <CurrentYear /> Support Copilot
          </span>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 transition-colors hover:text-foreground"
          >
            Home <ArrowRight className="size-3.5" />
          </Link>
        </footer>
      </section>
    </main>
  );
}
