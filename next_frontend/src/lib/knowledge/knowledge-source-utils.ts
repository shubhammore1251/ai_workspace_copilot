import type { KnowledgeFile } from "@/lib/api/services/files";

export const MAX_KNOWLEDGE_FILE_SIZE = 20 * 1024 * 1024;
export const ACCEPTED_KNOWLEDGE_EXTENSIONS = new Set([
  "pdf",
  "csv",
  "txt",
  "xlsx",
  "xls",
  "docx",
  "png",
  "jpg",
  "jpeg",
  "webp",
]);
export const ACTIVE_KNOWLEDGE_STATUSES = new Set(["pending", "processing"]);

export const KNOWLEDGE_STAGE_LABELS: Record<string, string> = {
  queued: "Waiting to start",
  extracting: "Extracting content",
  chunking: "Splitting into searchable sections",
  generating_embeddings: "Generating embeddings",
  indexing: "Indexing for search",
  completed: "Ready for your AI assistant",
  failed: "Processing failed",
};

export function formatKnowledgeFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function getKnowledgeSourceUrl(file: KnowledgeFile): string | null {
  const value = file.metadata?.source_url;
  return typeof value === "string" ? value : null;
}

export function getKnowledgeSourceName(file: KnowledgeFile) {
  return getKnowledgeSourceUrl(file) ?? file.original_filename;
}
