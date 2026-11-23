import type { ReactNode } from "react";
import { WorkspaceSessionProvider } from "@/components/providers/workspace-session-provider";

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
            <div>
              <p className="text-sm font-semibold">AI Workspace Copilot</p>
              <p className="text-xs text-muted-foreground">
                Platform administration
              </p>
            </div>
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
