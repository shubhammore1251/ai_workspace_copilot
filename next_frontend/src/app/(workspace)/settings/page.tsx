"use client";

import { Bell, ShieldCheck } from "lucide-react";

import { PageHeader, Panel } from "@/components/primitives";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import { useWorkspaceSession } from "@/components/providers/workspace-session-provider";
import { useEffect, useState } from "react";
import { usageLimitsAdminApi } from "@/lib/api/services/admin";

function FormField({
  label,
  htmlFor,
  children,
}: {
  label: string;
  htmlFor?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={htmlFor} className="text-sm font-medium">
        {label}
      </Label>
      {children}
    </div>
  );
}

function ComingSoon({
  icon: Icon,
  title,
  description,
}: {
  icon: typeof Bell;
  title: string;
  description: string;
}) {
  return (
    <Panel title={title}>
      <div className="flex min-h-52 flex-col items-center justify-center px-6 py-10 text-center">
        <span className="mb-4 grid size-12 place-items-center rounded-full bg-primary/10 text-primary">
          <Icon className="size-5" />
        </span>

        <p className="text-sm font-semibold">Coming soon</p>

        <p className="mt-2 max-w-md text-sm leading-6 text-muted-foreground">
          {description}
        </p>
      </div>
    </Panel>
  );
}

/*
Original notification and security preference row component.
Preserved for future implementation.

function Row({
  title,
  desc,
  defaultChecked = false,
}: {
  title: string;
  desc: string;
  defaultChecked?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-6 py-4">
      <div className="min-w-0 space-y-1">
        <p className="text-sm font-medium leading-5">{title}</p>
        <p className="text-sm leading-5 text-muted-foreground">{desc}</p>
      </div>

      <Switch defaultChecked={defaultChecked} aria-label={title} />
    </div>
  );
}
*/

export default function SettingsPage() {
  const { session, error } = useWorkspaceSession();
  const [usage, setUsage] = useState<Record<string, unknown> | null>(null);
  useEffect(() => {
    usageLimitsAdminApi
      .myUsage()
      .then(setUsage)
      .catch(() => setUsage(null));
  }, []);
  const loadError = error
    ? "Unable to load workspace details. Please refresh the page."
    : null;

  return (
    <div className="w-full max-w-4xl space-y-7">
      <PageHeader
        title="Settings"
        description="Ticket sources and AI tool connections are managed on the Connections page."
      />

      <Panel title="Current usage limits">
        {usage ? (
          <div className="space-y-3">
            <p className="text-xs text-muted-foreground">
              Daily allowances reset at 00:00 UTC. Your browser clock and
              timezone do not affect usage calculations.
            </p>
            {Boolean(usage.unlimited_access) ? (
              <p className="text-sm font-medium text-emerald-600">
                Unlimited access is enabled for this account.
              </p>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {Object.entries(
                  (usage.limits ?? {}) as Record<string, number>,
                ).map(([key, limit]) => {
                  const used = (usage.usage ?? {}) as Record<string, number>;
                  const hasUsage = typeof used[key] === "number";
                  return (
                    <div key={key} className="rounded-lg border p-3">
                      <p className="text-xs capitalize text-muted-foreground">
                        {key.replaceAll("_", " ")}
                      </p>
                      <p className="mt-1 text-sm font-semibold">
                        {hasUsage
                          ? `${used[key]} / ${limit}`
                          : `Up to ${limit}`}
                      </p>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            Usage information is currently unavailable.
          </p>
        )}
      </Panel>

      <Tabs defaultValue="profile" className="w-full space-y-5">
        <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1 bg-muted/60 p-1 sm:w-fit">
          <TabsTrigger value="profile" className="px-4 py-2">
            Workspace
          </TabsTrigger>

          {/* Team tab is hidden until team management is implemented. */}

          <TabsTrigger value="notifications" className="px-4 py-2">
            Notifications
          </TabsTrigger>

          <TabsTrigger value="security" className="px-4 py-2">
            Security
          </TabsTrigger>
        </TabsList>

        <TabsContent value="profile" className="mt-0">
          <Panel title="Workspace profile">
            {loadError ? (
              <p role="alert" className="py-4 text-sm text-destructive">
                {loadError}
              </p>
            ) : (
              <div className="space-y-6">
                <div className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
                  <FormField label="Workspace name" htmlFor="ws">
                    <Input
                      id="ws"
                      value={session?.workspace?.name ?? ""}
                      readOnly
                      placeholder="Workspace name"
                      className="h-10 bg-muted/40"
                    />
                  </FormField>

                  <FormField label="Registered email" htmlFor="em">
                    <Input
                      id="em"
                      type="email"
                      value={session?.user?.email ?? ""}
                      readOnly
                      placeholder="Registered email"
                      className="h-10 bg-muted/40"
                    />
                  </FormField>

                  <FormField label="Timezone">
                    <Select defaultValue="Asia/Kolkata" disabled>
                      <SelectTrigger aria-label="Timezone" className="h-10">
                        <SelectValue />
                      </SelectTrigger>

                      <SelectContent>
                        {[
                          "UTC",
                          "Asia/Kolkata",
                          "Europe/London",
                          "America/New_York",
                          "America/Los_Angeles",
                        ].map((timezone) => (
                          <SelectItem key={timezone} value={timezone}>
                            {timezone}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormField>
                </div>

                <div className="flex justify-end border-t pt-5">
                  <Button disabled>Save changes</Button>
                </div>

                <p className="text-xs leading-5 text-muted-foreground">
                  Updating your workspace details and changing your timezone
                  will be available soon.
                </p>
              </div>
            )}
          </Panel>
        </TabsContent>

        {/* Original Team tab implementation preserved for later.

        <TabsContent value="team" className="mt-0">
          <Panel title="Team members">
            Team member list and invitation functionality.
          </Panel>
        </TabsContent>

        */}

        <TabsContent value="notifications" className="mt-0">
          <ComingSoon
            icon={Bell}
            title="Notifications"
            description="Notification preferences and alerts will be available soon."
          />

          {/*
          Original notification settings preserved for future implementation.

          <Panel title="Notifications">
            <div className="divide-y">
              <Row
                title="Drafts awaiting review"
                desc="Notify me when a suggested reply needs review"
                defaultChecked
              />
              <Row
                title="Escalations"
                desc="Notify me when a ticket is escalated"
                defaultChecked
              />
              <Row
                title="Ingestion failures"
                desc="Notify me when a document fails to index"
                defaultChecked
              />
              <Row
                title="Daily summary"
                desc="Email a daily digest of workspace activity"
              />
            </div>
          </Panel>
          */}
        </TabsContent>

        <TabsContent value="security" className="mt-0">
          <ComingSoon
            icon={ShieldCheck}
            title="Security and sessions"
            description="Security preferences and session management will be available soon."
          />

          {/*
          Original security settings preserved for future implementation.

          <Panel title="Security and sessions">
            <div className="divide-y">
              <Row
                title="Require two-factor authentication"
                desc="For all team members"
              />
              <Row
                title="Sign out idle sessions"
                desc="After 12 hours of inactivity"
                defaultChecked
              />
            </div>
          </Panel>
          */}
        </TabsContent>
      </Tabs>
    </div>
  );
}
