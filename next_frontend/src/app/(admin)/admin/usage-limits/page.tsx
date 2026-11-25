"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { ArrowLeft, Save, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useWorkspaceSession } from "@/components/providers/workspace-session-provider";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  usageLimitsAdminApi,
  type UsageLimitConfiguration,
  type UsageLimitKey,
  type UserUsageAccess,
} from "@/lib/api/services/admin";

const fields: Array<{ key: UsageLimitKey; label: string; help: string }> = [
  {
    key: "workspace_documents",
    label: "Workspace documents",
    help: "Active knowledge documents per workspace.",
  },
  {
    key: "workspace_document_size_mb",
    label: "Maximum file size (MB, hard ceiling 20)",
    help: "Maximum size for each uploaded document.",
  },
  {
    key: "ticket_attachments_per_request",
    label: "Attachments per upload request",
    help: "Maximum number of files accepted in one request.",
  },
  {
    key: "conversation_attachments",
    label: "Attachments per conversation",
    help: "Maximum active attachments in a ticket chat conversation.",
  },
  {
    key: "tickets_per_day",
    label: "Ticket ingestion per user / day",
    help: "Daily total for ticket ingestion, enforced in UTC.",
  },
  {
    key: "api_ingestion_batch",
    label: "API ingestion batch",
    help: "Maximum tickets accepted in one API ingestion batch.",
  },
  {
    key: "email_ingestion_per_run",
    label: "Email ingestion per mailbox run",
    help: "Maximum emails processed in one mailbox polling run.",
  },
  {
    key: "chat_messages_per_conversation",
    label: "Chat messages per conversation",
    help: "New user messages per ticket conversation.",
  },
  {
    key: "chat_messages_per_day",
    label: "Chat messages per user / day",
    help: "Daily user message allowance, reset at 00:00 UTC.",
  },
  {
    key: "successful_tool_executions_per_conversation",
    label: "Successful tool executions per conversation",
    help: "Only successful executions consume this allowance; failed attempts can be retried.",
  },
  {
    key: "automation_rules",
    label: "Automation rules",
    help: "Maximum automation rules owned by a user.",
  },
];

export default function UsageLimitsAdminPage() {
  const router = useRouter();
  const { session, isLoading } = useWorkspaceSession();
  const [config, setConfig] = useState<UsageLimitConfiguration | null>(null);
  const [limits, setLimits] = useState<Partial<Record<UsageLimitKey, number>>>(
    {},
  );
  const [selectedUser, setSelectedUser] = useState("");
  const [access, setAccess] = useState<UserUsageAccess | null>(null);
  const [unlimited, setUnlimited] = useState(false);
  const [overrides, setOverrides] = useState<
    Partial<Record<UsageLimitKey, number>>
  >({});
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (isLoading) return;
    if (session?.user?.role !== "admin") {
      router.replace("/dashboard");
      return;
    }
    usageLimitsAdminApi
      .get()
      .then((result) => {
        setConfig(result);
        setLimits(result.limits);
      })
      .catch(() => toast.error("Unable to load usage configuration."))
      .finally(() => setLoading(false));
  }, [isLoading, router, session]);

  useEffect(() => {
    if (!selectedUser) {
      setAccess(null);
      setUnlimited(false);
      setOverrides({});
      setNote("");
      return;
    }
    usageLimitsAdminApi
      .getUser(selectedUser)
      .then((result) => {
        setAccess(result);
        setUnlimited(result.unlimited_access);
        setOverrides(result.limit_overrides);
        setNote(result.note ?? "");
      })
      .catch(() => toast.error("Unable to load this user's access settings."));
  }, [selectedUser]);

  const userLabel = useMemo(
    () => config?.users.find((user) => user.id === selectedUser)?.email ?? "",
    [config, selectedUser],
  );

  async function saveDefaults() {
    if (!config) return;
    setSaving(true);
    try {
      const values = Object.fromEntries(
        fields.map(({ key }) => [
          key,
          Number(limits[key] ?? config.defaults[key]),
        ]),
      ) as Record<UsageLimitKey, number>;
      if (
        Object.values(values).some(
          (value) => !Number.isInteger(value) || value < 0,
        )
      ) {
        toast.error("Limits must be non-negative whole numbers.");
        return;
      }
      await usageLimitsAdminApi.update(values);
      toast.success("Default usage limits saved.");
      const refreshed = await usageLimitsAdminApi.get();
      setConfig(refreshed);
      setLimits(refreshed.limits);
    } catch {
      toast.error("Unable to save default usage limits.");
    } finally {
      setSaving(false);
    }
  }

  async function saveUserAccess() {
    if (!selectedUser) return;
    setSaving(true);
    try {
      await usageLimitsAdminApi.updateUser(selectedUser, {
        unlimited_access: unlimited,
        limit_overrides: overrides,
        note: note.trim() || null,
      });
      toast.success(`Access settings saved for ${userLabel}.`);
    } catch {
      toast.error("Unable to save user access settings.");
    } finally {
      setSaving(false);
    }
  }

  if (loading || isLoading)
    return (
      <p className="text-sm text-muted-foreground">Loading usage limits…</p>
    );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
            <Link href="/admin">
              <ArrowLeft className="mr-2 size-4" />
              Admin overview
            </Link>
          </Button>
          <h1 className="text-2xl font-semibold tracking-tight">
            Usage limits & access
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Configure platform-wide usage allowances and individual access
            exceptions.
          </p>
        </div>
        <span className="rounded-full border px-3 py-1 text-xs font-medium">
          All daily quotas use UTC
        </span>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Default usage limits</CardTitle>
          <CardDescription>
            Applied to users unless an individual override or unlimited-access
            grant exists. A value of zero disables that allowance.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-5 md:grid-cols-2">
            {fields.map(({ key, label, help }) => (
              <div key={key} className="space-y-2">
                <Label htmlFor={key}>{label}</Label>
                <Input
                  id={key}
                  type="number"
                  min={0}
                  step={1}
                  value={limits[key] ?? config?.defaults[key] ?? 0}
                  onChange={(event) =>
                    setLimits((current) => ({
                      ...current,
                      [key]: Number(event.target.value),
                    }))
                  }
                />
                <p className="text-xs text-muted-foreground">{help}</p>
              </div>
            ))}
          </div>
          <div className="flex justify-end border-t pt-4">
            <Button onClick={saveDefaults} disabled={saving}>
              <Save className="mr-2 size-4" />
              Save defaults
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Individual user access</CardTitle>
          <CardDescription>
            Grant unlimited access or override selected limits for a specific
            account. No subscription or plan is created.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="space-y-2">
            <Label htmlFor="usage-user">User account</Label>
            <select
              id="usage-user"
              className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              value={selectedUser}
              onChange={(event) => setSelectedUser(event.target.value)}
            >
              <option value="">Select a user…</option>
              {config?.users.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.full_name} — {user.email}
                </option>
              ))}
            </select>
          </div>
          {access && (
            <div className="space-y-5 rounded-lg border p-4">
              <div className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <ShieldCheck className="size-5 text-muted-foreground" />
                  <div>
                    <p className="text-sm font-medium">Unlimited access</p>
                    <p className="text-xs text-muted-foreground">
                      Bypasses feature usage quotas for this account.
                    </p>
                  </div>
                </div>
                <Switch
                  checked={unlimited}
                  onCheckedChange={setUnlimited}
                  aria-label="Unlimited access"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="access-note">Administrative note</Label>
                <Input
                  id="access-note"
                  maxLength={500}
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                  placeholder="Reason for this access grant (optional)"
                />
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                {fields.map(({ key, label }) => (
                  <div key={key} className="space-y-1">
                    <Label htmlFor={`override-${key}`}>{label} override</Label>
                    <Input
                      id={`override-${key}`}
                      type="number"
                      min={0}
                      step={1}
                      value={overrides[key] ?? ""}
                      disabled={unlimited}
                      placeholder={`Default: ${config?.limits[key] ?? 0}`}
                      onChange={(event) =>
                        setOverrides((current) => {
                          const next = { ...current };
                          if (event.target.value === "") delete next[key];
                          else next[key] = Number(event.target.value);
                          return next;
                        })
                      }
                    />
                  </div>
                ))}
              </div>
              <div className="flex justify-end border-t pt-4">
                <Button onClick={saveUserAccess} disabled={saving}>
                  Save user access
                </Button>
              </div>
            </div>
          )}
          {!selectedUser && (
            <p className="text-sm text-muted-foreground">
              Select a user to view or change their access settings.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
