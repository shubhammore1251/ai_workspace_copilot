import { Icon } from "@iconify/react";
import { Loader2, Plug } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ConnectionStatusPill } from "@/components/connections/connection-status-pill";
import type {
  ConnectorConnection,
  ConnectorInfo,
} from "@/lib/api/services/connectors";

type IntegrationProviderCardProps = {
  provider: ConnectorInfo;
  connection: ConnectorConnection | null;
  busy: boolean;
  isBusy: boolean;
  onReconnect: (connection: ConnectorConnection, providerName: string) => void;
  onDisconnect: (connection: ConnectorConnection) => void;
  onConnect: (provider: ConnectorInfo) => void;
  onCheckStatus: (connectionId: string) => void;
};

export function IntegrationProviderCard({
  provider,
  connection,
  busy,
  isBusy,
  onReconnect,
  onDisconnect,
  onConnect,
  onCheckStatus,
}: IntegrationProviderCardProps) {
  const normalizedConnectionStatus = (connection?.status ?? "")
    .trim()
    .toLowerCase()
    .replaceAll("_", " ");
  const isConnected = ["connected", "active"].includes(
    normalizedConnectionStatus,
  );

  const handleReconnect = () => {
    if (connection) onReconnect(connection, provider.name);
  };
  const handleDisconnect = () => {
    if (connection) onDisconnect(connection);
  };
  const handleConnect = () => onConnect(provider);
  const handleCheckStatus = () => {
    if (connection) onCheckStatus(connection.id);
  };

  return (
    <article className="flex flex-col rounded-2xl border bg-card p-5 shadow-card">
      <div className="flex items-start justify-between">
        <span className="grid h-10 w-10 place-items-center overflow-hidden rounded-xl border bg-muted/30">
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
        <ConnectionStatusPill status={connection?.status ?? "not connected"} />
      </div>

      <h3 className="mt-3 font-semibold">{provider.name}</h3>
      <p className="mt-1 flex-1 text-sm text-muted-foreground">
        Authorize {provider.name} for permitted agent workflows.
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        {isConnected ? (
          <>
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={handleReconnect}
            >
              Reconnect
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="text-destructive"
              disabled={busy}
              onClick={handleDisconnect}
            >
              Disconnect
            </Button>
          </>
        ) : (
          <Button
            size="sm"
            disabled={busy || connection?.status === "pending"}
            onClick={handleConnect}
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
            disabled={busy}
            onClick={handleCheckStatus}
          >
            Check status
          </Button>
        )}
      </div>
    </article>
  );
}
