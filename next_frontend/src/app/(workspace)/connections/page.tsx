"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Copy,
  ExternalLink,
  KeyRound,
  Loader2,
  Mail,
  Plug,
  RefreshCw,
  ShieldAlert,
  Unplug,
  Webhook,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader, Panel, Pill } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  connectorsApi,
  type ConnectorConnection,
  type ConnectorInfo,
  type SupportMailbox,
} from "@/lib/api/services/connectors";
import {
  integrationsApi,
  type IntegrationCredential,
  type IntegrationCredentialCreated,
} from "@/lib/api/services/integrations";

import { Icon } from "@iconify/react";

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/$/, "");

type AuthFlow = {
  connectionId: string;
  redirectUrl: string;
  providerName: string;
  purpose: "support_inbound" | "general";
};

function formatDate(value?: string | null) {
  if (!value) return "Never";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unknown" : date.toLocaleString();
}

function StatusPill({ status }: { status: string }) {
  const tone: "success" | "warning" | "danger" | "neutral" =
    status === "connected" || status === "active"
      ? "success"
      : status === "pending"
        ? "warning"
        : status === "failed"
          ? "danger"
          : "neutral";
  return <Pill tone={tone}>{status.replaceAll("_", " ")}</Pill>;
}

async function copyText(value: string, label: string) {
  try {
    await navigator.clipboard.writeText(value);
    toast.success(`${label} copied`);
  } catch {
    toast.error(`Could not copy ${label.toLowerCase()}`);
  }
}

export default function ConnectionsPage() {
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [providers, setProviders] = useState<ConnectorInfo[]>([]);
  const [connections, setConnections] = useState<ConnectorConnection[]>([]);
  const [mailboxes, setMailboxes] = useState<SupportMailbox[]>([]);
  const [credentials, setCredentials] = useState<IntegrationCredential[]>([]);
  const [authFlow, setAuthFlow] = useState<AuthFlow | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(false);
  const [mailboxDialog, setMailboxDialog] = useState(false);
  const [editingMailbox, setEditingMailbox] = useState<SupportMailbox | null>(
    null,
  );
  const [mailboxEmail, setMailboxEmail] = useState("");
  const [mailboxKeywords, setMailboxKeywords] = useState("");
  const [mailboxBatchSize, setMailboxBatchSize] = useState("15");
  const [secret, setSecret] = useState<IntegrationCredentialCreated | null>(
    null,
  );

  const refresh = useCallback(async () => {
    setError(null);
    try {
      const [providerRows, connectionResult, mailboxRows, credentialRows] =
        await Promise.all([
          connectorsApi.list(),
          connectorsApi.connections(),
          connectorsApi.supportMailboxes(),
          integrationsApi.credentials(),
        ]);
      setProviders(providerRows);
      setConnections(connectionResult.connections);
      setMailboxes(mailboxRows);
      setCredentials(credentialRows);
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "Unable to load connection settings.";
      setError(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const supportMailbox = mailboxes[0] ?? null;
  const supportConnection = useMemo(
    () =>
      connections.find(
        (item) =>
          item.purpose === "support_inbound" &&
          item.support_mailbox_id === supportMailbox?.id,
      ) ?? null,
    [connections, supportMailbox],
  );
  const activeCredential =
    credentials.find((item) => item.status === "active") ?? null;

  const startOAuth = async (
    provider: string,
    providerName: string,
    purpose: "support_inbound" | "general",
    supportMailboxId?: string,
    displayName?: string,
  ) => {
    setBusy(provider + purpose);
    try {
      const result = await connectorsApi.connect(provider, {
        purpose,
        ...(supportMailboxId ? { support_mailbox_id: supportMailboxId } : {}),
        ...(displayName ? { display_name: displayName } : {}),
      });
      setAuthFlow({
        connectionId: result.connection_id,
        redirectUrl: result.redirect_url,
        providerName,
        purpose,
      });
      await refresh();
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to start authorization.",
      );
    } finally {
      setBusy(null);
    }
  };

  const checkConnection = useCallback(
    async (connectionId: string, quiet = false) => {
      try {
        const updated = await connectorsApi.connectionStatus(connectionId);
        setConnections((current) =>
          current.map((item) => (item.id === updated.id ? updated : item)),
        );
        if (updated.status === "connected") {
          if (!quiet) toast.success("Account connected successfully.");
          setAuthFlow(null);
          await refresh();
        } else if (updated.status === "failed") {
          if (!quiet)
            toast.error(
              "Authorization failed. Generate a new authorization link and try again.",
            );
        } else if (!quiet) {
          toast.info("Authorization is still pending.");
        }
        return updated.status;
      } catch (err) {
        if (!quiet)
          toast.error(
            err instanceof Error
              ? err.message
              : "Could not check connection status.",
          );
        return "error";
      }
    },
    [refresh],
  );

  useEffect(() => {
    if (!authFlow) return;
    const timer = window.setInterval(() => {
      void checkConnection(authFlow.connectionId, true);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [authFlow, checkConnection]);

  useEffect(() => {
    if (!authFlow) return;
    const onFocus = () => {
      void checkConnection(authFlow.connectionId, true);
    };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [authFlow, checkConnection]);

  const openMailboxDialog = (mailbox?: SupportMailbox | null) => {
    setEditingMailbox(mailbox ?? null);
    setMailboxEmail(mailbox?.support_email ?? "");
    setMailboxKeywords(mailbox?.subject_keywords.join(", ") ?? "");
    setMailboxBatchSize(String(mailbox?.batch_size ?? 15));
    setMailboxDialog(true);
  };

  const saveMailbox = async () => {
    const email = mailboxEmail.trim();
    if (!email) {
      toast.error("Enter the support inbox address.");
      return;
    }
    if (email.length > 320 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      toast.error("Enter a valid support inbox email address.");
      return;
    }
    const keywords = mailboxKeywords
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
    setBusy("mailbox");
    try {
      if (editingMailbox) {
        await connectorsApi.updateSupportMailbox(editingMailbox.id, {
          support_email: email,
          subject_keywords: keywords,
          batch_size: Number(mailboxBatchSize),
        });
        toast.success("Support inbox settings updated.");
      } else {
        const mailbox = await connectorsApi.createSupportMailbox({
          support_email: email,
          subject_keywords: keywords,
          batch_size: Number(mailboxBatchSize),
        });
        setMailboxDialog(false);
        await refresh();
        await startOAuth(
          "gmail",
          "Gmail support inbox",
          "support_inbound",
          mailbox.id,
        );
        return;
      }
      setMailboxDialog(false);
      await refresh();
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to save support inbox.",
      );
    } finally {
      setBusy(null);
    }
  };

  const reconnect = async (
    connection: ConnectorConnection,
    providerName: string,
  ) => {
    setBusy(connection.id);
    try {
      await connectorsApi.disconnect(connection.id);
      await refresh();
      await startOAuth(
        connection.provider,
        providerName,
        connection.purpose === "support_inbound"
          ? "support_inbound"
          : "general",
        connection.support_mailbox_id ?? undefined,
      );
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to reconnect account.",
      );
    } finally {
      setBusy(null);
    }
  };

  const disconnect = async (connection: ConnectorConnection) => {
    setBusy(connection.id);
    try {
      await connectorsApi.disconnect(connection.id);
      toast.success("Connection disconnected.");
      await refresh();
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to disconnect account.",
      );
    } finally {
      setBusy(null);
    }
  };

  const createOrRotateCredential = async (credentialId?: string) => {
    setBusy("credential");
    try {
      const created = credentialId
        ? await integrationsApi.rotateCredential(credentialId)
        : await integrationsApi.createCredential({
            name: "Support ticket API",
          });
      setSecret(created);
      await refresh();
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to issue API credentials.",
      );
    } finally {
      setBusy(null);
    }
  };

  const revokeCredential = async (credentialId: string) => {
    if (
      !window.confirm(
        "Revoke this API credential? Incoming requests using it will stop working.",
      )
    )
      return;
    setBusy("credential");
    try {
      await integrationsApi.revokeCredential(credentialId);
      toast.success("API credential revoked.");
      await refresh();
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : "Unable to revoke API credential.",
      );
    } finally {
      setBusy(null);
    }
  };

  const toolConnections = connections.filter(
    (item) => item.purpose === "general",
  );

  return (
    <div className="space-y-8">
      <PageHeader
        title="Connections"
        description="Manage incoming support channels and the external services your AI agents are authorized to use."
      />
      {error && (
        <div
          role="alert"
          className="rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive"
        >
          {error}{" "}
          <button className="ml-2 underline" onClick={() => void refresh()}>
            Retry
          </button>
        </div>
      )}

      <section className="space-y-3">
        <div>
          <h2 className="text-lg font-semibold">Ticket sources</h2>
          <p className="text-sm text-muted-foreground">
            Bring customer support requests into your workspace through the
            inbound API or a connected support mailbox.
          </p>
        </div>
        <div className="grid gap-5 xl:grid-cols-2">
          <Panel
            title={
              <span className="flex items-center gap-2">
                <Webhook className="h-4 w-4 text-primary" />
                Integration API
              </span>
            }
            description="Create tickets from your helpdesk, website, or backend."
            action={
              activeCredential ? (
                <StatusPill status="active" />
              ) : (
                <Pill tone="neutral">Not configured</Pill>
              )
            }
          >
            <div className="space-y-3">
              {activeCredential ? (
                <>
                  <div>
                    <p className="mb-1 text-xs text-muted-foreground">
                      Endpoint URL
                    </p>
                    <div className="flex items-center gap-2 rounded-lg border bg-muted/40 px-3 py-2">
                      <span className="min-w-0 flex-1 break-all font-mono text-xs">
                        {API_BASE}/integrations/webhooks/tickets
                      </span>
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() =>
                          void copyText(
                            `${API_BASE}/integrations/webhooks/tickets`,
                            "Endpoint URL",
                          )
                        }
                      >
                        <Copy className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                  <div>
                    <p className="mb-1 text-xs text-muted-foreground">
                      Client ID
                    </p>
                    <div className="flex items-center gap-2 rounded-lg border bg-muted/40 px-3 py-2">
                      <span className="min-w-0 flex-1 break-all font-mono text-xs">
                        {activeCredential.client_id}
                      </span>
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() =>
                          void copyText(activeCredential.client_id, "Client ID")
                        }
                      >
                        <Copy className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                  <div className="rounded-lg border p-3">
                    <div className="flex items-center gap-2 text-sm font-medium">
                      <KeyRound className="h-4 w-4" />
                      Client secret
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      The secret is only displayed immediately after creation or
                      rotation. If you did not save it, rotate to issue a new
                      one.
                    </p>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Last used: {formatDate(activeCredential.last_used_at)}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy === "credential"}
                      onClick={() =>
                        void createOrRotateCredential(activeCredential.id)
                      }
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Rotate secret
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="text-destructive"
                      disabled={busy === "credential"}
                      onClick={() => void revokeCredential(activeCredential.id)}
                    >
                      <ShieldAlert className="h-3.5 w-3.5" /> Revoke
                    </Button>
                  </div>
                </>
              ) : (
                <div className="rounded-xl border border-dashed p-5 text-center">
                  <p className="text-sm text-muted-foreground">
                    No active API credential exists yet.
                  </p>
                  <Button
                    className="mt-3"
                    size="sm"
                    disabled={busy === "credential"}
                    onClick={() => void createOrRotateCredential()}
                  >
                    {busy === "credential" && (
                      <Loader2 className="animate-spin" />
                    )}{" "}
                    Generate API credentials
                  </Button>
                </div>
              )}
              <details className="rounded-lg border px-3 py-2 text-sm">
                <summary className="cursor-pointer font-medium">
                  Setup instructions
                </summary>
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-muted-foreground">
                  <li>Send a POST request to the endpoint URL over HTTPS.</li>
                  <li>
                    Include <code>X-Client-ID</code> and{" "}
                    <code>X-Client-Secret</code> headers.
                  </li>
                  <li>
                    Send <code>external_ticket_id</code>, <code>subject</code>,
                    and <code>body</code>; optionally include{" "}
                    <code>customer_email</code> and <code>source</code>.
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
            description="Fetch incoming support emails and create tickets automatically."
            action={
              supportConnection ? (
                <StatusPill status={supportConnection.status} />
              ) : (
                <Pill tone="neutral">Not connected</Pill>
              )
            }
          >
            {supportMailbox ? (
              <div className="space-y-3">
                <div>
                  <p className="mb-1 text-xs text-muted-foreground">
                    Configured support address
                  </p>
                  <p className="rounded-lg border bg-muted/40 px-3 py-2 text-sm">
                    {supportMailbox.support_email}
                  </p>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <p className="text-xs text-muted-foreground">Provider</p>
                    <p className="mt-1 text-sm">Gmail</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground">
                      Last successful sync
                    </p>
                    <p className="mt-1 text-sm">
                      {formatDate(supportConnection?.last_email_sync_at)}
                    </p>
                  </div>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    Subject keywords
                  </p>
                  <p className="mt-1 text-sm">
                    {supportMailbox.subject_keywords.length
                      ? supportMailbox.subject_keywords.join(", ")
                      : "No keyword filter"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => openMailboxDialog(supportMailbox)}
                  >
                    Manage
                  </Button>
                  {supportConnection?.status === "connected" ? (
                    <>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={!!busy}
                        onClick={() =>
                          void reconnect(
                            supportConnection,
                            "Gmail support inbox",
                          )
                        }
                      >
                        Reconnect
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        className="text-destructive"
                        disabled={!!busy}
                        onClick={() => void disconnect(supportConnection)}
                      >
                        <Unplug className="h-3.5 w-3.5" /> Disconnect
                      </Button>
                    </>
                  ) : supportConnection?.status === "pending" ? (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!!busy}
                      onClick={() => void checkConnection(supportConnection.id)}
                    >
                      Check authorization status
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      disabled={!!busy}
                      onClick={() =>
                        void startOAuth(
                          "gmail",
                          "Gmail support inbox",
                          "support_inbound",
                          supportMailbox.id,
                        )
                      }
                    >
                      Connect Gmail account
                    </Button>
                  )}
                </div>
              </div>
            ) : (
              <div className="rounded-xl border border-dashed p-5 text-center">
                <p className="text-sm text-muted-foreground">
                  Add the address that receives your customer support emails.
                  You will authorize the Google account separately.
                </p>
                <Button
                  className="mt-3"
                  size="sm"
                  onClick={() => openMailboxDialog()}
                >
                  Add support inbox
                </Button>
              </div>
            )}
          </Panel>
        </div>
      </section>

      <section className="space-y-3">
        <div>
          <h2 className="text-lg font-semibold">AI tool connections</h2>
          <p className="text-sm text-muted-foreground">
            Authorize services that your agents can use. These connections do
            not ingest support inbox messages.
          </p>
        </div>
        {loading ? (
          <div className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading connections…
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {providers
              .filter(
                (provider) =>
                  provider.configured &&
                  provider.available_to_use &&
                  provider.is_implemented,
              )
              .map((provider) => {
                const connection =
                  toolConnections.find(
                    (item) =>
                      item.provider === provider.provider &&
                      item.status !== "disconnected",
                  ) ??
                  toolConnections.find(
                    (item) => item.provider === provider.provider,
                  ) ??
                  null;
                const isBusy =
                  busy === provider.provider + "general" ||
                  busy === connection?.id;
                return (
                  <div
                    key={provider.provider}
                    className="flex flex-col rounded-2xl border bg-card p-5 shadow-card"
                  >
                    <div className="flex items-start justify-between">
                      <span className="grid h-10 w-10 place-items-center rounded-xl border bg-muted/30 overflow-hidden">
                        {provider.logo_url ? (
                          <Icon
                            icon={provider.logo_url}
                            width={24}
                            height={24}
                            aria-label={`${provider.name} logo`}
                          />
                        ) : (
                          <Plug className="h-5 w-5 text-primary" />
                        )}
                      </span>

                      <StatusPill
                        status={connection?.status ?? "not connected"}
                      />
                    </div>
                    <h3 className="mt-3 font-semibold">{provider.name}</h3>
                    <p className="mt-1 flex-1 text-sm text-muted-foreground">
                      Authorize {provider.name} for permitted agent workflows.
                    </p>
                    <div className="mt-4 flex flex-wrap gap-2">
                      {connection?.status === "connected" ? (
                        <>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={!!busy}
                            onClick={() =>
                              void reconnect(connection, provider.name)
                            }
                          >
                            Reconnect
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="text-destructive"
                            disabled={!!busy}
                            onClick={() => void disconnect(connection)}
                          >
                            Disconnect
                          </Button>
                        </>
                      ) : (
                        <Button
                          size="sm"
                          disabled={!!busy || connection?.status === "pending"}
                          onClick={() =>
                            void startOAuth(
                              provider.provider,
                              provider.name,
                              "general",
                            )
                          }
                        >
                          {isBusy && <Loader2 className="animate-spin" />}
                          {connection?.status === "pending"
                            ? "Authorization pending"
                            : connection?.status === "failed"
                              ? "Try again"
                              : "Connect"}
                        </Button>
                      )}
                      {connection?.status === "pending" && (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={!!busy}
                          onClick={() => void checkConnection(connection.id)}
                        >
                          Check status
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
          </div>
        )}
        {!loading &&
          providers.every(
            (provider) =>
              !provider.configured ||
              !provider.available_to_use ||
              !provider.is_implemented,
          ) && (
            <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">
              No AI tool providers are configured on the backend. Configure the
              relevant Composio auth config IDs in the backend environment.
            </p>
          )}
      </section>

      <Dialog open={mailboxDialog} onOpenChange={setMailboxDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {editingMailbox ? "Manage support inbox" : "Add support inbox"}
            </DialogTitle>
            <DialogDescription>
              Configure the destination address that receives support requests.
              The Google account used to read it is selected in the separate
              authorization step.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="support-email">Support inbox email</Label>
              <Input
                id="support-email"
                type="email"
                maxLength={320}
                value={mailboxEmail}
                onChange={(event) => setMailboxEmail(event.target.value)}
                placeholder="support@yourcompany.com"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="support-keywords">
                Subject keywords (optional)
              </Label>
              <Textarea
                id="support-keywords"
                value={mailboxKeywords}
                onChange={(event) => setMailboxKeywords(event.target.value)}
                placeholder="support, help, issue (comma separated)"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="support-batch">Emails per polling batch</Label>
              <Input
                id="support-batch"
                type="number"
                min={10}
                max={20}
                value={mailboxBatchSize}
                onChange={(event) => setMailboxBatchSize(event.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setMailboxDialog(false)}>
              Cancel
            </Button>
            <Button
              disabled={busy === "mailbox"}
              onClick={() => void saveMailbox()}
            >
              {busy === "mailbox" && <Loader2 className="animate-spin" />}
              {editingMailbox ? "Save changes" : "Save and connect"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!authFlow}
        onOpenChange={(open) => {
          if (!open) setAuthFlow(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Connect {authFlow?.providerName}</DialogTitle>
            <DialogDescription>
              Authorize the account in the browser profile where the intended
              Google or provider account is signed in. You can also copy the
              link and open it in another browser or profile.
            </DialogDescription>
          </DialogHeader>
          {authFlow && (
            <div className="space-y-3">
              <div className="rounded-lg border bg-muted/30 p-3">
                <p className="mb-1 text-xs font-medium text-muted-foreground">
                  Authorization link
                </p>
                <p className="break-all font-mono text-xs">
                  {authFlow.redirectUrl}
                </p>
                <Button
                  className="mt-2 w-full"
                  variant="outline"
                  onClick={() =>
                    void copyText(authFlow.redirectUrl, "Authorization link")
                  }
                >
                  <Copy className="h-4 w-4" /> Copy authorization link
                </Button>
              </div>
              <Button
                className="w-full"
                onClick={() =>
                  window.open(
                    authFlow.redirectUrl,
                    "composio-oauth",
                    "popup,width=620,height=760,noopener,noreferrer",
                  )
                }
              >
                <ExternalLink className="h-4 w-4" /> Open authorization in new
                window
              </Button>
              <div className="flex items-center gap-2 rounded-lg bg-muted/40 p-3 text-xs text-muted-foreground">
                <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                Waiting for authorization. This window checks the connection
                status automatically.
              </div>
              <Button
                variant="secondary"
                className="w-full"
                disabled={checkingAuth}
                onClick={async () => {
                  setCheckingAuth(true);
                  await checkConnection(authFlow.connectionId);
                  setCheckingAuth(false);
                }}
              >
                {checkingAuth && <Loader2 className="animate-spin" />}
                <CheckCircle2 className="h-4 w-4" /> Check connection now
              </Button>
            </div>
          )}
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAuthFlow(null)}>
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={!!secret}
        onOpenChange={(open) => {
          if (!open) setSecret(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Save your client secret</DialogTitle>
            <DialogDescription>
              This secret is displayed only once. Copy it now and store it
              securely in your sending system or secret manager.
            </DialogDescription>
          </DialogHeader>
          {secret && (
            <div className="space-y-3">
              <div>
                <Label>Client ID</Label>
                <div className="mt-1 flex gap-2">
                  <Input readOnly value={secret.client_id} />
                  <Button
                    variant="outline"
                    size="icon"
                    onClick={() => void copyText(secret.client_id, "Client ID")}
                  >
                    <Copy className="h-4 w-4" />
                  </Button>
                </div>
              </div>
              <div>
                <Label>Client secret</Label>
                <div className="mt-1 flex gap-2">
                  <Input readOnly value={secret.client_secret} />
                  <Button
                    variant="outline"
                    size="icon"
                    onClick={() =>
                      void copyText(secret.client_secret, "Client secret")
                    }
                  >
                    <Copy className="h-4 w-4" />
                  </Button>
                </div>
              </div>
              <p className="text-xs text-muted-foreground">
                {secret.signing_instructions}
              </p>
            </div>
          )}
          <DialogFooter>
            <Button onClick={() => setSecret(null)}>I have saved it</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
