import { BrandMark } from "@/components/shared/brand-mark";

export function AppLoadingScreen({
  label = "Loading your workspace",
}: {
  label?: string;
}) {
  return (
    <main
      className="relative grid min-h-screen place-items-center overflow-hidden bg-background px-6"
      role="status"
      aria-live="polite"
    >
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,hsl(var(--primary)/0.10),transparent_55%)]" />
      <div className="relative flex w-full max-w-xs flex-col items-center rounded-2xl border border-border/70 bg-card/80 px-8 py-9 text-center shadow-xl shadow-primary/5 backdrop-blur">
        <BrandMark
          size={48}
          className="rounded-2xl shadow-lg shadow-primary/20"
        />
        <p className="mt-4 text-sm font-semibold tracking-tight">
          Support Copilot
        </p>
        <div className="mt-6 h-1 w-40 overflow-hidden rounded-full bg-muted">
          <div className="h-full w-1/2 animate-[loading-bar_1.4s_ease-in-out_infinite] rounded-full bg-primary" />
        </div>
        <p className="mt-3 text-xs text-muted-foreground">{label}…</p>
      </div>
    </main>
  );
}
