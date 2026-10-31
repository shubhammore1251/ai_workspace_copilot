export type ApiErrorDetails = unknown;

export interface ApiError {
  message: string;
  details?: ApiErrorDetails | null;
}

export interface PaginationMeta {
  limit: number;
  has_more: boolean;
  next_cursor?: string | null;
  previous_cursor?: string | null;
  total?: number;
  offset?: number;
}

export interface ApiMeta {
  pagination?: PaginationMeta | null;
  [key: string]: unknown;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  error: ApiError | null;
  meta?: ApiMeta | null;
  status_code: number;
}

export interface PaginatedResult<T> {
  data: T[];
  pagination: PaginationMeta | null;
}

export interface ApiRequestConfig {
  headers?: Record<string, string>;
  params?: Record<string, unknown>;
  signal?: AbortSignal;
  timeout?: number;
  responseType?: "json" | "blob" | "arraybuffer" | "text";
}

export interface RequestOptions<TBody = unknown> extends ApiRequestConfig {
  body?: TBody;
}
