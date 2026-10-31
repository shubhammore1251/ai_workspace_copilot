import Link from "next/link";
import { ArrowLeft, ArrowRight, ShieldCheck } from "lucide-react";

import { LoginForm } from "@/components/login-form";
import { CurrentYear } from "@/components/current-year";

export default function LoginPage() {
  return (
    <main className="relative flex min-h-screen overflow-hidden bg-background">
      {/* Decorative background */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-48 -top-48 size-[520px] rounded-full bg-primary/[0.04] blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-64 -right-40 size-[600px] rounded-full bg-primary/[0.05] blur-3xl"
      />

      {/* Left branding panel */}
      <section className="relative hidden w-1/2 flex-col justify-between overflow-hidden border-r border-border bg-muted/30 p-12 lg:flex xl:p-16">
        <div className="absolute -right-32 top-1/3 size-[420px] rotate-45 border border-primary/10" />
        <div className="absolute -right-20 top-[38%] size-[300px] rotate-45 border border-primary/10" />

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
            Resolve support tickets
            <br />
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

      {/* Login panel */}
      <section className="relative flex min-h-screen w-full flex-col lg:w-1/2">
        <header className="flex h-20 items-center justify-between px-5 sm:px-8 lg:justify-end lg:px-12">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground lg:hidden"
          >
            <ArrowLeft className="size-4" />
            Back to home
          </Link>

          <p className="hidden text-sm text-muted-foreground sm:block">
            Don't have an account?{" "}
            <Link
              href="/signup"
              className="font-semibold text-primary hover:underline"
            >
              Sign up
            </Link>
          </p>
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
                Welcome back
              </p>

              <h2 className="text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">
                Sign in to your account
              </h2>

              <p className="mt-3 text-sm leading-6 text-muted-foreground">
                Sign in to review and manage your support tickets.
              </p>
            </div>

            <LoginForm />

            <p className="mt-8 text-center text-xs leading-5 text-muted-foreground">
              By continuing, you agree to use Support Copilot in accordance with
              its terms and privacy policy.
            </p>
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
            Home
            <ArrowRight className="size-3.5" />
          </Link>
        </footer>
      </section>
    </main>
  );
}
