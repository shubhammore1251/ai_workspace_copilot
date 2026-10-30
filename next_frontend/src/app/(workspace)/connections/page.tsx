
"use client";

import { useState, type ReactNode } from "react";
import {
  Copy,
  KeyRound,
  Mail,
  RefreshCw,
  ShieldAlert,
  Webhook,
} from "lucide-react";
import { toast } from "sonner";

import {
  PageHeader,
  Panel,
  Pill,
  PrototypeNote,
} from "@/components/primitives";
import { Button } from "@/components/ui/button";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";

function CopyField({
  label,
  value,
  mono = true,
  copy = true,
}: {
  label: string;
  value: string;
  mono?: boolean;
  copy?: boolean;
}) {
  const handleCopy = async () => {
    try {
      if (!navigator.clipboard?.writeText) {
        toast.error("Clipboard access is unavailable");
        return;
      }

      await navigator.clipboard.writeText(value);
      toast.success(`${label} copied`);
    } catch {
      toast.error(`Could not copy ${label}`);
    }
  };

  return (
    <div>
      <p className="mb-1 text-xs text-muted-foreground">{label}</p>

      <div className="flex items-center gap-2 rounded-lg border bg-muted/40 px-3 py-2">
        <span
          className={`min-w-0 flex-1 truncate text-sm ${
            mono ? "font-mono text-[13px]" : ""
          }`}
        >
          {value}
        </span>

        {copy && (
          <button
            type="button"
            aria-label={`Copy ${label}`}
            className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            onClick={handleCopy}
          >
            <Copy className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    </div>
  );
}

function Confirm({
  trigger,
  title,
  desc,
  action,
  onConfirm,
}: {
  trigger: ReactNode;
  title: string;
  desc: string;
  action: string;
  onConfirm: () => void;
}) {
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        {trigger}
      </AlertDialogTrigger>

      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>
            {desc}
          </AlertDialogDescription>
        </AlertDialogHeader>

        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>
            {action}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

const GmailIcon = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5">
    <path
      fill="#EA4335"
      d="M2 6.5 12 13l10-6.5V18a2 2 0 0 1-2 2h-2V9.8l-6 3.9-6-3.9V20H4a2 2 0 0 1-2-2z"
    />
    <path
      fill="#FBBC04"
      d="M2 6.5V6a2 2 0 0 1 3.2-1.6L12 9l6.8-4.6A2 2 0 0 1 22 6v.5L12 13z"
      opacity=".9"
    />
  </svg>
);

const DriveIcon = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5">
    <path fill="#0F9D58" d="M8 3h8l6 10.5h-8z" />
    <path fill="#4285F4" d="M2 18l4-7 4 7z" />
    <path fill="#FBBC04" d="M8 3 2 13.5 5 19l6-10.5z" />
    <path fill="#4285F4" d="M5 19h14l3-5.5H8z" />
  </svg>
);

const SheetsIcon = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5">
    <path
      fill="#0F9D58"
      d="M6 2h9l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"
    />
    <path
      fill="#fff"
      d="M8 11h8v7H8zm1 1v2h2.5v-2zm3.5 0v2H15v-2zM9 15v2h2.5v-2zm3.5 0v2H15v-2z"
    />
  </svg>
);

const tools = [
  {
    id: "gmail",
    name: "Gmail",
    Icon: GmailIcon,
    desc: "Let authorized agent workflows read or draft email on your behalf.",
  },
  {
    id: "drive",
    name: "Google Drive",
    Icon: DriveIcon,
    desc: "Let authorized workflows look up files in shared drives.",
  },
  {
    id: "sheets",
    name: "Google Sheets",
    Icon: SheetsIcon,
    desc: "Let authorized workflows read or append rows to spreadsheets.",
  },
];

export default function ConnectionsPage() {
  const [secretVersion, setSecretVersion] = useState(3);

  const [inbox, setInbox] = useState<
    "connected" | "disconnected"
  >("connected");

  const [toolState, setToolState] = useState<
    Record<string, "not_connected" | "pending">
  >({
    gmail: "not_connected",
    drive: "not_connected",
    sheets: "not_connected",
  });

  return (
    <div className="space-y-8">
      <PageHeader
        title="Connections"
        description="Ticket sources bring support tickets in. AI tool connections let authorized agent workflows use external services. They are managed separately."
      />

      <section>
        <div className="mb-3">
          <h2 className="text-lg font-semibold">
            Ticket sources
          </h2>

          <p className="text-sm text-muted-foreground">
            Incoming tickets can be received through a webhook or fetched
            from a supported connected inbox, depending on the integration
            implemented.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Panel
            title={
              <span className="flex items-center gap-2">
                <Webhook className="h-4 w-4 text-primary" />
                Webhook
              </span>
            }
            description="POST tickets from your helpdesk or form backend"
            action={<Pill tone="success">Active</Pill>}
          >
            <div className="space-y-3">
              <CopyField
                label="Webhook URL"
                value="https://api.workspacecopilot.app/v1/webhooks/tickets/ws_northwind"
              />

              <CopyField
                label="Client ID"
                value="wc_client_7f3a9d21"
              />

              <div>
                <p className="mb-1 text-xs text-muted-foreground">
                  Client secret
                </p>

                <div className="flex items-center gap-2 rounded-lg border bg-muted/40 px-3 py-2">
                  <KeyRound className="h-3.5 w-3.5 text-muted-foreground" />

                  <span className="flex-1 font-mono text-[13px]">
                    wcs_••••••••••••••••{secretVersion}a1c
                  </span>
                </div>

                <p className="mt-1 text-xs text-muted-foreground">
                  Secrets are shown once when issued and cannot be viewed
                  again. Rotate to issue a new one.
                </p>
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <Confirm
                  trigger={
                    <Button variant="outline" size="sm">
                      <RefreshCw /> Regenerate secret
                    </Button>
                  }
                  title="Regenerate client secret?"
                  desc="The current secret will stop working. Senders must be updated with the new secret."
                  action="Regenerate"
                  onConfirm={() => {
                    setSecretVersion((version) => version + 1);
                    toast("Secret rotated (demo)", {
                      description:
                        "In production the new secret is displayed once.",
                    });
                  }}
                />

                <Confirm
                  trigger={
                    <Button
                      variant="outline"
                      size="sm"
                      className="text-danger"
                    >
                      <ShieldAlert /> Revoke
                    </Button>
                  }
                  title="Revoke webhook secret?"
                  desc="All webhook requests will be rejected until a new secret is issued."
                  action="Revoke"
                  onConfirm={() =>
                    toast("Revoke requested (demo)")
                  }
                />
              </div>

              <details className="rounded-lg border px-3 py-2 text-sm">
                <summary className="cursor-pointer font-medium">
                  Setup instructions
                </summary>

                <ol className="mt-2 list-decimal space-y-1 pl-5 text-muted-foreground">
                  <li>
                    Copy the webhook URL and client ID into your sending
                    system.
                  </li>
                  <li>
                    Sign each request with the client secret issued at
                    creation.
                  </li>
                  <li>
                    Send a test ticket and confirm it appears in the Inbox.
                  </li>
                </ol>
              </details>
            </div>
          </Panel>

          <Panel
            title={
              <span className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-primary" />
                Support inbox
              </span>
            }
            description="Fetch tickets from a connected support mailbox"
            action={
              <Pill
                tone={
                  inbox === "connected" ? "success" : "neutral"
                }
              >
                {inbox === "connected"
                  ? "Connected"
                  : "Not connected"}
              </Pill>
            }
          >
            {inbox === "connected" ? (
              <div className="space-y-3">
                <CopyField
                  label="Connected address"
                  value="support@northwind.app"
                  mono={false}
                  copy={false}
                />

                <div className="grid grid-cols-2 gap-3">
                  <CopyField
                    label="Provider"
                    value="Google Workspace"
                    mono={false}
                    copy={false}
                  />

                  <CopyField
                    label="Last successful sync"
                    value="Today, 16:48"
                    mono={false}
                    copy={false}
                  />
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast("Reconnect is a demo action")
                    }
                  >
                    Reconnect
                  </Button>

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toast("Manage is a demo action")
                    }
                  >
                    Manage
                  </Button>

                  <Confirm
                    trigger={
                      <Button
                        variant="outline"
                        size="sm"
                        className="text-danger"
                      >
                        Disconnect
                      </Button>
                    }
                    title="Disconnect support inbox?"
                    desc="New emails will no longer be fetched as tickets. Existing tickets are kept."
                    action="Disconnect"
                    onConfirm={() => setInbox("disconnected")}
                  />
                </div>
              </div>
            ) : (
              <div className="rounded-xl border border-dashed p-6 text-center">
                <p className="text-sm text-muted-foreground">
                  No support inbox connected.
                </p>

                <Button
                  size="sm"
                  className="mt-3"
                  onClick={() => setInbox("connected")}
                >
                  Connect inbox (demo)
                </Button>
              </div>
            )}
          </Panel>
        </div>
      </section>

      <section>
        <div className="mb-3">
          <h2 className="text-lg font-semibold">
            AI tool connections
          </h2>

          <p className="text-sm text-muted-foreground">
            Managed through Composio. These let authorized agent
            workflows use external services — they do not bring tickets in.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {tools.map((tool) => {
            const state = toolState[tool.id];

            return (
              <div
                key={tool.id}
                className="flex flex-col rounded-2xl border bg-card p-5 shadow-card"
              >
                <div className="flex items-start justify-between">
                  <span className="grid h-10 w-10 place-items-center rounded-xl border bg-card">
                    <tool.Icon />
                  </span>

                  <Pill
                    tone={
                      state === "pending" ? "warning" : "neutral"
                    }
                  >
                    {state === "pending"
                      ? "Awaiting backend"
                      : "Not connected"}
                  </Pill>
                </div>

                <p className="mt-3 font-semibold">
                  {tool.name}
                </p>

                <p className="mt-1 flex-1 text-sm text-muted-foreground">
                  {tool.desc}
                </p>

                <div className="mt-4 flex gap-2">
                  {state === "pending" ? (
                    <>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          toast("Reconnect is a demo action")
                        }
                      >
                        Reconnect
                      </Button>

                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          setToolState((current) => ({
                            ...current,
                            [tool.id]: "not_connected",
                          }))
                        }
                      >
                        Disconnect
                      </Button>
                    </>
                  ) : (
                    <Button
                      size="sm"
                      onClick={() => {
                        setToolState((current) => ({
                          ...current,
                          [tool.id]: "pending",
                        }));

                        toast("Demo: OAuth not started", {
                          description:
                            "Connection status will come from the backend.",
                        });
                      }}
                    >
                      Connect
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-4">
          <PrototypeNote>
            No OAuth flow runs in this prototype. A tool will only show
            as connected once the backend confirms it.
          </PrototypeNote>
        </div>
      </section>
    </div>
  );
}
