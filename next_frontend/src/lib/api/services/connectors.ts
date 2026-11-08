import { apiDelete, apiGet, apiPatch, apiPost } from "../request";
import { API_URLS } from "../urls";

export type ConnectorStatus =
  | "pending"
  | "connected"
  | "failed"
  | "disconnected";
export type ConnectorPurpose = "support_inbound" | "outbound_email" | "general";

export interface ConnectorInfo {
  provider: string;
  name: string;
  toolkit_slug: string;
  configured: boolean;
  logo_url: string;
  status: "active" | "inactive" | "unavailable";
  available_to_use: boolean;
  is_implemented: boolean;
}

export interface ConnectorConnection {
  id: string;
  provider: string;
  purpose: ConnectorPurpose;
  display_name: string;
  status: ConnectorStatus;
  support_mailbox_id: string | null;
  created_at: string;
  updated_at: string;
  last_email_sync_at: string | null;
}

export interface SupportMailbox {
  id: string;
  support_email: string;
  subject_keywords: string[];
  batch_size: number;
  is_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface SupportMailboxPayload {
  support_email: string;
  subject_keywords?: string[];
  batch_size?: number;
  is_enabled?: boolean;
}

export interface ConnectPayload {
  purpose: ConnectorPurpose;
  display_name?: string;
  support_mailbox_id?: string;
}

export interface ConnectResponse {
  connection_id: string;
  redirect_url: string;
  status: ConnectorStatus;
}

export const connectorsApi = {
  list: () => apiGet<ConnectorInfo[]>(API_URLS.connectors.list),
  connect: (provider: string, payload: ConnectPayload) =>
    apiPost<ConnectResponse>(API_URLS.connectors.connect(provider), payload),
  connections: () =>
    apiGet<{ connections: ConnectorConnection[] }>(
      API_URLS.connectors.connections,
    ),
  connectionStatus: (connectionId: string) =>
    apiGet<ConnectorConnection>(
      API_URLS.connectors.connectionStatus(connectionId),
    ),
  disconnect: (connectionId: string) =>
    apiDelete<{ message: string }>(
      API_URLS.connectors.disconnect(connectionId),
    ),
  supportMailboxes: () =>
    apiGet<SupportMailbox[]>(API_URLS.connectors.supportMailboxes),
  createSupportMailbox: (payload: SupportMailboxPayload) =>
    apiPost<SupportMailbox>(API_URLS.connectors.supportMailboxes, payload),
  updateSupportMailbox: (
    mailboxId: string,
    payload: Partial<SupportMailboxPayload>,
  ) =>
    apiPatch<SupportMailbox>(
      API_URLS.connectors.supportMailbox(mailboxId),
      payload,
    ),
  deleteSupportMailbox: (mailboxId: string) =>
    apiDelete<void>(API_URLS.connectors.supportMailbox(mailboxId)),
};
