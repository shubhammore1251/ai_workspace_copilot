"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BookOpen,
  ChartNoAxesCombined,
  ChevronsUpDown,
  LayoutDashboard,
  Link2,
  MessageSquare,
  Settings,
  Ticket,
} from "lucide-react";

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarSeparator,
} from "@/components/ui/sidebar";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { authApi, type CurrentSessionResult } from "@/lib/api/services/auth";
import { useLogout } from "@/hooks/use-logout";
import { useTicketStore } from "@/store/ticket-store";

const primaryNavigation = [
  { title: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { title: "Inbox", href: "/inbox", icon: Ticket },
  { title: "Knowledge Base", href: "/knowledge", icon: BookOpen },
  { title: "Chat Assistant", href: "/chat", icon: MessageSquare },
  { title: "Analytics", href: "/analytics", icon: ChartNoAxesCombined },
  { title: "Automations", href: "/automations", icon: Activity },
  { title: "Connections", href: "/connections", icon: Link2 },
];

export function getInitials(name?: string | null) {
  if (!name?.trim()) return "U";

  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

export function WorkspaceSidebar() {
  const pathname = usePathname();
  const [session, setSession] = useState<CurrentSessionResult | null>(null);
  const { handleLogout, isLoggingOut } = useLogout();
  const inboxBadge = useTicketStore((state) => state.inboxBadge);

  useEffect(() => {
    let active = true;

    authApi
      .session()
      .then((result) => {
        if (active) setSession(result);
      })
      .catch(() => {
        if (active) setSession(null);
      });

    return () => {
      active = false;
    };
  }, []);

  const workspaceName = session?.workspace?.name || "Workspace";
  const userName =
    session?.user?.full_name || session?.user?.email || "Account";
  const userEmail = session?.user?.email || "";

  return (
    <Sidebar collapsible="icon" className="border-r border-sidebar-border">
      <SidebarHeader className="gap-4 px-3 py-4">
        <Link
          href="/dashboard"
          aria-label="Support Copilot"
          className="flex min-w-0 items-center gap-2.5 px-1 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-0"
        >
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground shadow-sm">
            <MessageSquare className="size-[18px]" />
          </span>

          <span className="min-w-0 group-data-[collapsible=icon]:hidden">
            <span className="block truncate text-[15px] font-semibold tracking-tight">
              Support Copilot
            </span>
            <span className="block truncate text-xs text-muted-foreground">
              Customer support workspace
            </span>
          </span>
        </Link>

        <div className="group-data-[collapsible=icon]:hidden">
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                title={workspaceName}
                className="flex h-10 w-full items-center justify-between gap-2 rounded-lg border border-sidebar-border bg-sidebar px-3 text-left text-sm hover:bg-sidebar-accent"
              >
                <span className="truncate font-medium">{workspaceName}</span>
                <ChevronsUpDown className="size-4 shrink-0 text-muted-foreground" />
              </button>
            </DropdownMenuTrigger>

            <DropdownMenuContent align="start" className="w-60">
              <DropdownMenuLabel>Workspace</DropdownMenuLabel>
              <DropdownMenuItem disabled>{workspaceName}</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup className="px-3 py-2">
          <SidebarGroupLabel className="px-2 text-[10px] font-semibold uppercase tracking-[0.12em]">
            Main
          </SidebarGroupLabel>

          <SidebarGroupContent>
            <SidebarMenu className="gap-1">
              {primaryNavigation.map((item) => {
                const active =
                  pathname === item.href ||
                  pathname.startsWith(`${item.href}/`);

                const Icon = item.icon;

                return (
                  <SidebarMenuItem key={item.href}>
                    <SidebarMenuButton
                      asChild
                      isActive={active}
                      tooltip={item.title}
                      className="h-10 px-3 text-[13px] font-medium data-[active=true]:bg-primary/10 data-[active=true]:font-semibold data-[active=true]:text-primary data-[active=true]:[&>svg]:text-primary"
                    >
                      <Link href={item.href}>
                        <Icon className="size-[17px]" />

                        <span>{item.title}</span>

                        {item.href === "/inbox" && inboxBadge > 0 && (
                          <span className="ml-auto rounded-md bg-sidebar-accent px-1.5 py-0.5 text-[10px] text-sidebar-accent-foreground group-data-[collapsible=icon]:hidden">
                            {inboxBadge > 99 ? "99+" : inboxBadge}
                          </span>
                        )}
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                );
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="px-3 pb-3">
        <SidebarSeparator className="mb-2" />

        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              asChild
              isActive={
                pathname === "/settings" || pathname.startsWith("/settings/")
              }
              tooltip="Settings"
              className="h-10 px-3 text-[13px] font-medium data-[active=true]:bg-primary/10 data-[active=true]:font-semibold data-[active=true]:text-primary data-[active=true]:[&>svg]:text-primary"
            >
              <Link href="/settings">
                <Settings className="size-[17px]" />
                <span>Settings</span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>

          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <SidebarMenuButton
                  className="mt-1 h-12 bg-sidebar-accent/70 px-2.5"
                  tooltip={userName}
                >
                  <Avatar className="size-8 rounded-lg">
                    <AvatarFallback className="rounded-lg bg-primary text-xs font-semibold text-primary-foreground">
                      {getInitials(session?.user?.full_name)}
                    </AvatarFallback>
                  </Avatar>

                  <span className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
                    <span className="block truncate text-[13px] font-semibold">
                      {userName}
                    </span>
                    <span className="block truncate text-[11px] text-muted-foreground">
                      {userEmail}
                    </span>
                  </span>

                  <ChevronsUpDown className="ml-auto size-4 group-data-[collapsible=icon]:hidden" />
                </SidebarMenuButton>
              </DropdownMenuTrigger>

              <DropdownMenuContent side="top" align="start" className="w-56">
                <DropdownMenuLabel>
                  <span className="block truncate">{userName}</span>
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
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}
