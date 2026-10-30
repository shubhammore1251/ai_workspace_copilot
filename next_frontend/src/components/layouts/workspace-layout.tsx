"use client";

import type { ReactNode } from "react";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { WorkspaceSidebar } from "@/components/layouts/workspace-sidebar";
import { WorkspaceHeader } from "@/components/layouts/workspace-header";
import { TooltipProvider } from "@/components/ui/tooltip";

export function WorkspaceLayout({ children }: { children: ReactNode }) {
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
