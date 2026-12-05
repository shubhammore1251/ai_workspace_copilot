"use client";

import { Bell, ChevronDown, Search } from "lucide-react";
import { Icon } from "@iconify/react";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { useLogout } from "@/hooks/use-logout";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useWorkspaceSession } from "@/components/providers/workspace-session-provider";
import { getInitials } from "./workspace-sidebar";
import Link from "next/link";
import { isDemoMode } from "@/lib/api/demo-adapter";

const GITHUB_REPOSITORY_URL =
  "https://github.com/shubhammore1251/ai_workspace_copilot";

export function WorkspaceHeader() {
  const { handleLogout, isLoggingOut } = useLogout();
  const { session } = useWorkspaceSession();

  const userName =
    session?.user?.full_name || session?.user?.email || "Account";
  const userEmail = session?.user?.email || "";

  return (
    <div className="sticky top-0 z-20">
      {isDemoMode ? (
        <div className="flex min-h-8 flex-wrap items-center justify-center gap-x-3 gap-y-1 border-b border-blue-200 bg-blue-50 px-4 py-1.5 text-center text-xs text-blue-700 dark:border-blue-900 dark:bg-[#111b32] dark:text-blue-300">
          <span
            className="size-1.5 rounded-full bg-blue-500"
            aria-hidden="true"
          />
          <span className="font-semibold">Demo mode</span>
          <span className="text-blue-700/80 dark:text-blue-300/80">
            Sample workspace data · Actions are simulated and never sent to
            external services
          </span>
          <a
            href={GITHUB_REPOSITORY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 font-semibold text-blue-700 transition-colors hover:text-blue-900 hover:underline dark:text-blue-300 dark:hover:text-blue-100"
            aria-label="View AI Workspace Copilot on GitHub"
          >
            <Icon icon="mdi:github" className="size-4" />
            GitHub
          </a>
        </div>
      ) : null}

      <header className="flex h-[68px] items-center justify-between gap-3 border-b bg-background/95 px-4 backdrop-blur sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <SidebarTrigger className="-ml-2" />
          <div className="hidden h-5 w-px bg-border sm:block" />
          <p className="truncate text-sm font-medium text-muted-foreground">
            Workspace
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative hidden w-56 md:block lg:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              placeholder="Search tickets..."
              className="h-9 rounded-full border-border bg-muted/50 pl-9 text-sm focus-visible:bg-background"
            />
            <kbd className="pointer-events-none absolute right-3 top-1/2 hidden -translate-y-1/2 rounded border bg-background px-1.5 py-0.5 text-[10px] text-muted-foreground lg:inline">
              ⌘ K
            </kbd>
          </div>

          <ThemeToggle />

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="relative rounded-full"
                aria-label="Notifications"
              >
                <Bell className="size-[18px]" />
                <span className="absolute right-2 top-2 size-2 rounded-full border-2 border-background bg-primary" />
              </Button>
            </DropdownMenuTrigger>

            <DropdownMenuContent align="end" className="w-72">
              <DropdownMenuLabel className="flex items-center justify-between">
                Notifications
                <span className="text-xs font-normal text-muted-foreground">
                  2 new
                </span>
              </DropdownMenuLabel>
              <DropdownMenuSeparator />

              <DropdownMenuItem className="items-start py-2">
                <span>
                  <span className="block text-sm font-medium">
                    Ticket awaiting review
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    TCK-1042 needs your approval · 4m ago
                  </span>
                </span>
              </DropdownMenuItem>

              <DropdownMenuItem className="items-start py-2">
                <span>
                  <span className="block text-sm font-medium">
                    New ticket received
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    A billing request was received · 18m ago
                  </span>
                </span>
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="h-9 gap-2 rounded-full px-1.5">
                <Avatar className="size-8">
                  <AvatarFallback className="bg-primary text-xs font-semibold text-primary-foreground">
                    {getInitials(session?.user?.full_name)}
                  </AvatarFallback>
                </Avatar>
                <span className="hidden text-sm font-medium lg:inline">
                  {userName}
                </span>
                <ChevronDown className="hidden size-3.5 text-muted-foreground lg:inline" />
              </Button>
            </DropdownMenuTrigger>

            <DropdownMenuContent align="end" className="w-48">
              <DropdownMenuLabel>
                <span className="block">{userName}</span>
                <span className="text-xs font-normal text-muted-foreground">
                  {userEmail}
                </span>
              </DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem asChild>
                <Link href="/settings">Workspace settings</Link>
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                onSelect={handleLogout}
                disabled={isLoggingOut}
                className="text-destructive focus:text-destructive"
              >
                {isLoggingOut ? "Signing out..." : "Sign out"}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </header>
    </div>
  );
}
