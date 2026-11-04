import { apiDelete, apiGet, apiPost } from "../request";
import { API_URLS } from "../urls";

export interface IntegrationCredential {
  id: string;
  name: string;
  client_id: string;
  status: "active" | "revoked" | string;
  created_at: string;
  revoked_at: string | null;
  last_used_at: string | null;
}

export interface IntegrationCredentialCreated extends IntegrationCredential {
  client_secret: string;
  signing_instructions: string;
}

export const integrationsApi = {
  credentials: () =>
    apiGet<IntegrationCredential[]>(API_URLS.integrations.credentials),
  createCredential: (payload: { name: string }) =>
    apiPost<IntegrationCredentialCreated>(
      API_URLS.integrations.credentials,
      payload,
    ),
  rotateCredential: (credentialId: string) =>
    apiPost<IntegrationCredentialCreated>(
      API_URLS.integrations.rotateCredential(credentialId),
    ),
  revokeCredential: (credentialId: string) =>
    apiDelete<void>(API_URLS.integrations.revokeCredential(credentialId)),
};
