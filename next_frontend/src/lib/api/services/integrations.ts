import { apiDelete, apiGet, apiPost } from "../request";
import { API_URLS } from "../urls";

export const integrationsApi = {
  credentials: () => apiGet<unknown[]>(API_URLS.integrations.credentials),
  createCredential: (payload: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.integrations.credentials, payload),
  rotateCredential: (credentialId: string) =>
    apiPost<unknown>(API_URLS.integrations.rotateCredential(credentialId)),
  revokeCredential: (credentialId: string) =>
    apiDelete<void>(API_URLS.integrations.revokeCredential(credentialId)),
};
