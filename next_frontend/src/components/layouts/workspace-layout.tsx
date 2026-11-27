"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { WorkspaceSidebar } from "@/components/layouts/workspace-sidebar";
import { WorkspaceHeader } from "@/components/layouts/workspace-header";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AppLoadingScreen } from "@/components/shared/app-loading-screen";
import { useTicketStore } from "@/store/ticket-store";
import {
  WorkspaceSessionProvider,
  useWorkspaceSession,
} from "@/components/providers/workspace-session-provider";

function WorkspaceShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { session, isLoading } = useWorkspaceSession();
  const refreshTicketCounts = useTicketStore(
    (state) => state.refreshTicketCounts,
  );
  const authenticated = Boolean(session?.user?.id && session.session);
  const isAdmin = session?.user?.role === "admin";

  useEffect(() => {
    if (isLoading) return;
    if (!authenticated) router.replace("/login");
    else if (isAdmin) router.replace("/admin");
    else if (session?.user?.onboarding_status === "pending") {
      router.replace("/onboarding/knowledge");
    }
  }, [
    authenticated,
    isAdmin,
    isLoading,
    router,
    session?.user?.onboarding_status,
  ]);

  useEffect(() => {
    if (authenticated && !isAdmin) void refreshTicketCounts();
  }, [authenticated, isAdmin, refreshTicketCounts]);

  useEffect(() => {
    if (!authenticated || isAdmin) return;
    const interval = window.setInterval(() => {
      void refreshTicketCounts(true);
    }, 30_000);
    return () => window.clearInterval(interval);
  }, [authenticated, isAdmin, refreshTicketCounts]);

  if (
    isLoading ||
    !authenticated ||
    isAdmin ||
    session?.user?.onboarding_status === "pending"
  ) {
    return <AppLoadingScreen label="Checking your session" />;
  }

  return (
    <TooltipProvider>
      <SidebarProvider defaultOpen>
        <WorkspaceSidebar />
        <SidebarInset className="min-w-0 bg-background">
          <WorkspaceHeader />
          <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8">
            <div className="mx-auto w-full max-w-[1600px]">{children}</div>
          </main>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  );
}

export function WorkspaceLayout({ children }: { children: ReactNode }) {
  return (
    <WorkspaceSessionProvider>
      <WorkspaceShell>{children}</WorkspaceShell>
    </WorkspaceSessionProvider>
  );
}
