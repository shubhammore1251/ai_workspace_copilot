import { apiDelete, apiGet, apiPost, apiPatch } from "../request";
import { API_URLS } from "../urls";

export const connectorsApi = {
  list: () => apiGet<unknown[]>(API_URLS.connectors.list),
  connect: (provider: string, payload?: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.connectors.connect(provider), payload ?? {}),
  connections: () => apiGet<unknown>(API_URLS.connectors.connections),
  connectionStatus: (connectionId: string) =>
    apiGet<unknown>(API_URLS.connectors.connectionStatus(connectionId)),
  disconnect: (connectionId: string) =>
    apiDelete<unknown>(API_URLS.connectors.disconnect(connectionId)),
  supportMailboxes: () => apiGet<unknown[]>(API_URLS.connectors.supportMailboxes),
  createSupportMailbox: (payload: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.connectors.supportMailboxes, payload),
  updateSupportMailbox: (mailboxId: string, payload: Record<string, unknown>) =>
    apiPatch<unknown>(API_URLS.connectors.supportMailbox(mailboxId), payload),
  deleteSupportMailbox: (mailboxId: string) =>
    apiDelete<void>(API_URLS.connectors.supportMailbox(mailboxId)),
};
