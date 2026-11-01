"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { WorkspaceSidebar } from "@/components/layouts/workspace-sidebar";
import { WorkspaceHeader } from "@/components/layouts/workspace-header";
import { TooltipProvider } from "@/components/ui/tooltip";
import { authApi } from "@/lib/api/services/auth";
import { useTicketStore } from "@/store/ticket-store";

export function WorkspaceLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [checkingSession, setCheckingSession] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const refreshTicketCounts = useTicketStore((state) => state.refreshTicketCounts);

  useEffect(() => {
    let active = true;

    authApi.session()
      .then((currentSession) => {
        if (!currentSession?.user?.id || !currentSession.session) {
          throw new Error("The session response is invalid.");
        }
        if (active) {
          setAuthenticated(true);
          void refreshTicketCounts();
        }
      })
      .catch(() => {
        if (active) router.replace("/login");
      })
      .finally(() => {
        if (active) setCheckingSession(false);
      });

    return () => {
      active = false;
    };
  }, [router, refreshTicketCounts]);

  useEffect(() => {
    if (!authenticated) return;
    const interval = window.setInterval(() => {
      void refreshTicketCounts(true);
    }, 30_000);
    return () => window.clearInterval(interval);
  }, [authenticated, refreshTicketCounts]);

  if (checkingSession || !authenticated) {
    return (
      <main className="grid min-h-screen place-items-center bg-background">
        <div className="size-7 animate-spin rounded-full border-2 border-primary border-t-transparent" role="status" aria-label="Checking session" />
      </main>
    );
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