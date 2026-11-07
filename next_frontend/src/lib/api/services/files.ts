import { apiDelete, apiGet, apiPost } from "../request";
import { API_URLS } from "../urls";

export type FileIngestionStatus =
  | "pending"
  | "processing"
  | "completed"
  | "failed";

export interface KnowledgeFile {
  id: string;
  conversation_id?: string | null;
  message_id?: string | null;
  ticket_id?: string | null;
  ticket_conversation_id?: string | null;
  ticket_message_id?: string | null;
  download_url?: string | null;
  original_filename: string;
  extension: string;
  content_type: string;
  size_bytes: number;
  file_role: string;
  artifact_type: string;
  metadata: Record<string, unknown>;
  ingestion_status: FileIngestionStatus;
  ingestion_progress: number;
  ingestion_stage: string;
  ingestion_error: string | null;
  created_at: string;
  updated_at: string;
}

export const filesApi = {
  list: (params: Record<string, unknown> = {}) =>
    apiGet<KnowledgeFile[]>(API_URLS.files.list, { params }),
  upload: (formData: FormData) =>
    apiPost<KnowledgeFile, FormData>(API_URLS.files.upload, formData),
  ingestUrl: (payload: Record<string, unknown>) =>
    apiPost<KnowledgeFile>(API_URLS.files.ingestUrl, payload),
  detail: (fileId: string, params?: Record<string, unknown>) =>
    apiGet<KnowledgeFile>(API_URLS.files.detail(fileId), { params }),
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
