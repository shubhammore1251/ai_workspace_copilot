import type { Metadata } from "next";
import type { ReactNode } from "react";
import { WorkspaceSessionProvider } from "@/components/providers/workspace-session-provider";
import Link from "next/link";
import { BrandMark } from "@/components/shared/brand-mark";

export default function AdminRouteLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <WorkspaceSessionProvider>
      <div className="min-h-screen bg-background">
        <header className="border-b bg-card">
          <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
            <Link
              href="/admin"
              className="flex items-center gap-3"
              aria-label="Support Copilot admin home"
            >
              <BrandMark size={36} className="shrink-0 rounded-lg" />
              <span>
                <span className="block text-sm font-semibold">
                  Support Copilot
                </span>
                <span className="block text-xs text-muted-foreground">
                  Platform administration
                </span>
              </span>
            </Link>
            <span className="rounded-full border px-3 py-1 text-xs font-medium">
              Admin Console
            </span>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>
      </div>
    </WorkspaceSessionProvider>
  );
}

export const metadata: Metadata = {
  robots: { index: false, follow: false },
};
