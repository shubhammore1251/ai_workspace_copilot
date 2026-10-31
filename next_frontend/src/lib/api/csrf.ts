import type { AxiosInstance } from "axios";

let csrfToken: string | null = null;
let bootstrapPromise: Promise<string> | null = null;

export function setCsrfToken(token: string | null | undefined): void {
  csrfToken = token?.trim() || null;
}

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function clearCsrfToken(): void {
  csrfToken = null;
  bootstrapPromise = null;
}

export async function ensureCsrfToken(
  client: AxiosInstance,
): Promise<string> {
  if (csrfToken) return csrfToken;

  if (!bootstrapPromise) {
    bootstrapPromise = client
      .get<{ success: boolean; data?: { csrf_token?: string } }>(
        "/auth/csrf",
      )
      .then((response) => {
        const token = response.data?.data?.csrf_token;

        if (!token) {
          throw new Error("The server did not return a CSRF token.");
        }

        csrfToken = token;
        return token;
      })
      .finally(() => {
        bootstrapPromise = null;
      });
  }

  return bootstrapPromise;
}
