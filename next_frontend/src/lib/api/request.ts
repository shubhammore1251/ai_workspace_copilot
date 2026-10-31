import type { AxiosRequestConfig, Method } from "axios";
import { apiClient } from "./client";
import { normalizeApiError } from "./errors";
import type {
  ApiResponse,
  PaginatedResult,
  PaginationMeta,
  RequestOptions,
} from "./types";

function isEnvelope<T>(value: unknown): value is ApiResponse<T> {
  return (
    typeof value === "object" &&
    value !== null &&
    "success" in value &&
    "data" in value &&
    "error" in value
  );
}

async function execute<TResponse, TBody = unknown>(
  method: Method,
  url: string,
  options: RequestOptions<TBody> = {},
): Promise<{ data: TResponse; pagination: PaginationMeta | null }> {
  try {
    const config: AxiosRequestConfig = {
      url,
      method,
      data: options.body,
      headers: options.headers,
      params: options.params,
      signal: options.signal,
      timeout: options.timeout,
      responseType: options.responseType,
    };

    const response = await apiClient.request<unknown>(config);
    if (response.status === 204 || response.data == null) {
      return { data: undefined as TResponse, pagination: null };
    }

    if (isEnvelope<TResponse>(response.data)) {
      if (!response.data.success || response.data.error) {
        throw normalizeApiError(response.data.error ?? { message: "Request failed." });
      }
      return {
        data: response.data.data,
        pagination: response.data.meta?.pagination ?? null,
      };
    }

    return { data: response.data as TResponse, pagination: null };
  } catch (error) {
    throw normalizeApiError(error);
  }
}

export async function apiRequest<TResponse, TBody = unknown>(
  method: Method,
  url: string,
  options: RequestOptions<TBody> = {},
): Promise<TResponse> {
  const result = await execute<TResponse, TBody>(method, url, options);
  return result.data;
}

export const apiGet = <T>(url: string, options?: RequestOptions) =>
  apiRequest<T>("GET", url, options);
export const apiPost = <T, B = unknown>(url: string, body?: B, options?: Omit<RequestOptions<B>, "body">) =>
  apiRequest<T, B>("POST", url, { ...options, body });
export const apiPatch = <T, B = unknown>(url: string, body?: B, options?: Omit<RequestOptions<B>, "body">) =>
  apiRequest<T, B>("PATCH", url, { ...options, body });
export const apiPut = <T, B = unknown>(url: string, body?: B, options?: Omit<RequestOptions<B>, "body">) =>
  apiRequest<T, B>("PUT", url, { ...options, body });
export const apiDelete = <T>(url: string, options?: RequestOptions) =>
  apiRequest<T>("DELETE", url, options);

export async function apiGetPaginated<T>(
  url: string,
  params: Record<string, unknown> = {},
  options: RequestOptions = {},
): Promise<PaginatedResult<T>> {
  const result = await execute<T[]>("GET", url, {
    ...options,
    params: { ...params, ...options.params },
  });
  return { data: result.data, pagination: result.pagination };
}
