import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { clearCsrfToken, ensureCsrfToken, setCsrfToken } from "./csrf";
import type { ApiResponse } from "./types";
import { demoAxiosAdapter, isDemoMode } from "./demo-adapter";

const baseURL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://localhost:8000/api/v1";

export const apiClient = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 30_000,
  headers: { Accept: "application/json" },
  ...(isDemoMode ? { adapter: demoAxiosAdapter } : {}),
});

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
const PUBLIC_AUTH_PATHS = new Set([
  "/auth/login",
  "/auth/register",
  "/auth/verify-email",
  "/auth/resend-verification",
  "/auth/forgot-password",
  "/auth/reset-password",
  "/auth/route-access",
  "/auth/verify-password-reset",
]);
let redirectingToLogin = false;

function redirectForExpiredSession(path: string) {
  if (typeof window === "undefined" || PUBLIC_AUTH_PATHS.has(path)) return;
  const currentPath = window.location.pathname;
  if (
    [
      "/login",
      "/signup",
      "/forgot-password",
      "/verify-email",
      "/reset-password",
    ].includes(currentPath)
  )
    return;
  if (redirectingToLogin) return;
  redirectingToLogin = true;
  clearCsrfToken();
  window.location.replace(
    `/login?reason=session-expired&next=${encodeURIComponent(currentPath + window.location.search)}`,
  );
}
const CSRF_EXEMPT_PATHS = new Set([
  "/auth/login",
  "/auth/register",
  "/auth/verify-email",
  "/auth/resend-verification",
  "/auth/forgot-password",
  "/auth/reset-password",
  "/auth/route-access",
  "/auth/verify-password-reset",
  "/auth/csrf",
]);

apiClient.interceptors.request.use(
  async (config: InternalAxiosRequestConfig) => {
    config.withCredentials = true;
    const method = (config.method || "get").toUpperCase();
    const path = (config.url || "").split("?")[0].replace(/^\/api\/v1/, "");

    if (
      !isDemoMode &&
      !SAFE_METHODS.has(method) &&
      !CSRF_EXEMPT_PATHS.has(path)
    ) {
      const token = await ensureCsrfToken(apiClient);
      config.headers.set("X-CSRF-Token", token);
    }

    return config;
  },
);

apiClient.interceptors.response.use(
  (response) => {
    const payload = response.data as ApiResponse<unknown> | undefined;
    const token =
      payload?.data &&
      typeof payload.data === "object" &&
      "csrf_token" in payload.data
        ? (payload.data as { csrf_token?: string }).csrf_token
        : undefined;

    if (token) setCsrfToken(token);
    return response;
  },
  (error: AxiosError) => {
    const status = error.response?.status;
    const requestUrl = error.config?.url || "";
    const normalizedPath = requestUrl.split("?")[0].replace(/^\/api\/v1/, "");
    if (status === 401 && !PUBLIC_AUTH_PATHS.has(normalizedPath)) {
      redirectForExpiredSession(normalizedPath);
    }

    const responseData = error.response?.data as
      | { error?: { message?: string }; detail?: unknown }
      | undefined;
    const errorMessage = responseData?.error?.message ?? responseData?.detail;
    if (
      (status === 401 && requestUrl.includes("/auth/csrf")) ||
      (status === 403 &&
        typeof errorMessage === "string" &&
        errorMessage.toLowerCase().includes("csrf"))
    ) {
      // Clear stale state; the failed request is not replayed automatically.
      // The next state-changing request will bootstrap a fresh token.
      clearCsrfToken();
    }

    return Promise.reject(error);
  },
);
