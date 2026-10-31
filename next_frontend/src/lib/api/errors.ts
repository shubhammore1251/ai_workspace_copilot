import axios from "axios";
import type { ApiError } from "./types";

export class ApiRequestError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly details?: unknown;

  constructor(error: ApiError, status: number, code?: string) {
    super(error.message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
    this.details = error.details;
  }
}

export function normalizeApiError(error: unknown): ApiRequestError {
  if (axios.isAxiosError(error)) {
    const payload = error.response?.data as
      | { error?: ApiError; detail?: unknown; status_code?: number }
      | undefined;
    const detail = payload?.error?.details ?? payload?.detail;
    const message =
      payload?.error?.message ||
      (typeof detail === "string" ? detail : undefined) ||
      error.message ||
      "An unexpected API error occurred.";

    return new ApiRequestError(
      { message, details: detail },
      error.response?.status ?? 0,
      error.code,
    );
  }

  if (error instanceof Error) {
    return new ApiRequestError({ message: error.message }, 0);
  }

  return new ApiRequestError(
    { message: "An unexpected API error occurred.", details: error },
    0,
  );
}
