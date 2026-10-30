"use client";

import { toast } from "sonner";
import { UserPlus } from "lucide-react";

import { team } from "@/lib/mock-data";
import {
  PageHeader,
  Panel,
  Pill,
  PrototypeNote,
} from "@/components/primitives";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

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

export default function SettingsPage() {
  const save = () => {
    toast.success("Saved locally (demo)", {
      description: "Not persisted to a backend.",
    });
  };

  return (
    <div className="w-full max-w-4xl space-y-7">
      <PageHeader
        title="Settings"
        description="Ticket sources and AI tool connections are managed on the Connections page."
      />

      <Tabs defaultValue="profile" className="w-full space-y-5">
        <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1 bg-muted/60 p-1 sm:w-fit">
          <TabsTrigger value="profile" className="px-4 py-2">
            Workspace
          </TabsTrigger>
          <TabsTrigger value="team" className="px-4 py-2">
            Team
          </TabsTrigger>
          <TabsTrigger value="notifications" className="px-4 py-2">
            Notifications
          </TabsTrigger>
          <TabsTrigger value="security" className="px-4 py-2">
            Security
          </TabsTrigger>
        </TabsList>

        <TabsContent value="profile" className="mt-0">
          <Panel title="Workspace profile">
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
                <FormField label="Workspace name" htmlFor="ws">
                  <Input
                    id="ws"
                    defaultValue="Northwind Analytics"
                    className="h-10"
                  />
                </FormField>

                <FormField label="Registered email" htmlFor="em">
                  <Input
                    id="em"
                    type="email"
                    defaultValue="maya@northwind.app"
                    className="h-10"
                  />
                </FormField>

                <FormField label="Timezone">
                  <Select defaultValue="Asia/Kolkata">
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
                <Button onClick={save}>Save changes</Button>
              </div>
            </div>
          </Panel>
        </TabsContent>

        <TabsContent value="team" className="mt-0">
          <Panel
            title="Team members"
            action={
              <Button
                size="sm"
                variant="outline"
                onClick={() => toast("Invite is a demo action")}
              >
                <UserPlus className="mr-1.5 h-4 w-4" />
                Invite
              </Button>
            }
          >
            <ul className="divide-y">
              {team.map((member) => (
                <li
                  key={member.email}
                  className="flex items-center gap-4 py-4 first:pt-1 last:pb-1"
                >
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
                    {member.name
                      .split(" ")
                      .map((part) => part[0])
                      .join("")}
                  </span>

                  <div className="min-w-0 flex-1 space-y-1">
                    <p className="text-sm font-medium">{member.name}</p>
                    <p className="truncate text-sm text-muted-foreground">
                      {member.email}
                    </p>
                  </div>

                  <Pill tone={member.role === "Admin" ? "ai" : "neutral"}>
                    {member.role}
                  </Pill>
                </li>
              ))}
            </ul>
          </Panel>
        </TabsContent>

        <TabsContent value="notifications" className="mt-0">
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
        </TabsContent>

        <TabsContent value="security" className="mt-0">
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
        </TabsContent>
      </Tabs>

      <PrototypeNote>
        Settings are not saved in this prototype.
      </PrototypeNote>
    </div>
  );
}