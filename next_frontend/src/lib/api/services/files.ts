import { apiDelete, apiGet, apiPost } from "../request";
import { API_URLS } from "../urls";

export const filesApi = {
  list: (params: Record<string, unknown> = {}) =>
    apiGet<unknown[]>(API_URLS.files.list, { params }),
  upload: (formData: FormData) =>
    apiPost<unknown, FormData>(API_URLS.files.upload, formData),
  ingestUrl: (payload: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.files.ingestUrl, payload),
  detail: (fileId: string, params?: Record<string, unknown>) =>
    apiGet<unknown>(API_URLS.files.detail(fileId), { params }),
  ingest: (fileId: string, params?: Record<string, unknown>) =>
    apiPost<unknown>(API_URLS.files.ingest(fileId), undefined, { params }),
  extraction: (fileId: string, params?: Record<string, unknown>) =>
    apiGet<unknown>(API_URLS.files.extraction(fileId), { params }),
  download: (fileId: string, params?: Record<string, unknown>) =>
    apiGet<Blob>(API_URLS.files.download(fileId), {
      params,
      headers: { Accept: "application/octet-stream" },
      responseType: "blob",
    }),
  delete: (fileId: string, params?: Record<string, unknown>) =>
    apiDelete<unknown>(API_URLS.files.detail(fileId), { params }),
};
