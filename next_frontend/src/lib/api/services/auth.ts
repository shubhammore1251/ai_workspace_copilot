import { apiGet, apiPost, apiDelete } from "../request";
import { API_URLS } from "../urls";
import { clearCsrfToken } from "../csrf";

export interface AuthUser {
  id: string;
  email: string;
  full_name?: string;
  role?: "admin" | "user";
  admin_mfa_enabled?: boolean;
  [key: string]: unknown;
}

export interface Workspace {
  id: string;
  name: string;
  [key: string]: unknown;
}

export interface AuthResult {
  user: AuthUser;
  csrf_token: string;
}

export interface CurrentSessionResult {
  user: AuthUser;
  session: Record<string, unknown>;
  workspace: Workspace | null;
}

export interface MessageResult {
  message: string;
}

export interface CsrfResult {
  csrf_token: string;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  workspace_name: string;
}

export interface OtpPayload {
  email: string;
  code: string;
}

export const authApi = {
  register: (payload: RegisterPayload) =>
    apiPost<MessageResult>(API_URLS.auth.register, payload),

  verifyEmail: (payload: OtpPayload) =>
    apiPost<AuthResult>(API_URLS.auth.verifyEmail, payload),

  resendVerification: (email: string) =>
    apiPost<MessageResult>(API_URLS.auth.resendVerification, { email }),

  login: (payload: { email: string; password: string }) =>
    apiPost<AuthResult>(API_URLS.auth.login, payload),

  forgotPassword: (email: string) =>
    apiPost<MessageResult>(API_URLS.auth.forgotPassword, { email }),

  resetPassword: (payload: OtpPayload & { new_password: string }) =>
    apiPost<MessageResult>(API_URLS.auth.resetPassword, payload),

  logout: async () => {
    const result = await apiPost<MessageResult>(API_URLS.auth.logout);
    clearCsrfToken();
    return result;
  },

  me: () => apiGet<AuthUser>(API_URLS.auth.me),
  session: () => apiGet<CurrentSessionResult>(API_URLS.auth.session),
  csrf: () => apiGet<CsrfResult>(API_URLS.auth.csrf),
  sessions: () => apiGet<unknown[]>(API_URLS.auth.sessions),

  revokeSession: (sessionId: string) =>
    apiDelete<MessageResult>(API_URLS.auth.revokeSession(sessionId)),
};
