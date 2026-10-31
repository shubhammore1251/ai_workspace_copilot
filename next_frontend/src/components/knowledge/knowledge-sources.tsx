"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BookOpen,
  FileText,
  Globe,
  Loader2,
  Link2,
  RefreshCw,
  Scissors,
  Search,
  Trash2,
  UploadCloud,
  Boxes,
  Layers,
} from "lucide-react";
import { toast } from "sonner";

import { PageHeader, Panel } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { filesApi, type KnowledgeFile } from "@/lib/api/services/files";
import {
  canAddWorkspaceSources,
  getWorkspaceSourceLimitMessage,
  MAX_WORKSPACE_SOURCES,
} from "@/lib/knowledge/workspace-source-limit";

const MAX_FILE_SIZE = 20 * 1024 * 1024;
const ACCEPTED_EXTENSIONS = new Set([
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
  "wav",
  "mp3",
  "m4a",
  "ogg",
  "flac",
]);
const ACTIVE_STATUSES = new Set(["pending", "processing"]);

const stageLabels: Record<string, string> = {
  queued: "Waiting to start",
  extracting: "Extracting content",
  chunking: "Splitting into searchable sections",
  generating_embeddings: "Generating embeddings",
  indexing: "Indexing for search",
  completed: "Ready for your AI assistant",
  failed: "Processing failed",
};

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function sourceUrl(file: KnowledgeFile): string | null {
  const value = file.metadata?.source_url;
  return typeof value === "string" ? value : null;
}

export function KnowledgeSources({
  mode,
}: {
  mode: "onboarding" | "knowledge";
}) {
  const router = useRouter();
  const fileInput = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<KnowledgeFile[]>([]);
  const [url, setUrl] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const result = await filesApi.list({ scope: "workspace" });
      setFiles(result);
      setLoadError(null);
    } catch {
      setLoadError(
        "Unable to load your knowledge sources. Please refresh the page.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const hasActiveJobs = files.some((file) =>
    ACTIVE_STATUSES.has(file.ingestion_status),
  );
  const sourceLimitReached = !canAddWorkspaceSources(files.length);
  const sourceUsageMessage = loading
    ? "Checking your workspace source usage..."
    : loadError
      ? "Unable to verify available source slots. Refresh the page before adding sources."
      : sourceLimitReached
        ? `You have reached the maximum of ${MAX_WORKSPACE_SOURCES} knowledge sources. Remove an existing source before adding another.`
        : `${files.length}/${MAX_WORKSPACE_SOURCES} sources used. You can add ${MAX_WORKSPACE_SOURCES - files.length} more ${MAX_WORKSPACE_SOURCES - files.length === 1 ? "source" : "sources"}. Upload documents or add public webpage URLs to make them available to your AI assistant.`;

  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(() => void refresh(), 2500);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, refresh]);

  const visibleFiles = useMemo(
    () =>
      files.filter(
        (file) =>
          file.original_filename.toLowerCase().includes(query.toLowerCase()) ||
          (sourceUrl(file) ?? "").toLowerCase().includes(query.toLowerCase()),
      ),
    [files, query],
  );

  const completedCount = files.filter(
    (file) => file.ingestion_status === "completed",
  ).length;
  const failedCount = files.filter(
    (file) => file.ingestion_status === "failed",
  ).length;
  const activeCount = files.filter((file) =>
    ACTIVE_STATUSES.has(file.ingestion_status),
  ).length;

  const uploadFiles = async (selected: FileList | File[]) => {
    const selectedFiles = Array.from(selected);
    if (!selectedFiles.length || submitting) return;
    setSubmitting(true);
    let currentSourceCount = files.length;

    for (const file of selectedFiles) {
      if (!canAddWorkspaceSources(currentSourceCount)) {
        toast.error(getWorkspaceSourceLimitMessage());
        break;
      }
      const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
      if (!ACCEPTED_EXTENSIONS.has(extension)) {
        toast.error(`${file.name}: This file type is not supported.`);
        continue;
      }
      if (file.size <= 0 || file.size > MAX_FILE_SIZE) {
        toast.error(`${file.name}: Files must be between 1 byte and 20 MB.`);
        continue;
      }

      try {
        const form = new FormData();
        form.append("file", file);
        form.append("scope", "workspace");
        const uploaded = await filesApi.upload(form);
        currentSourceCount += 1;
        await filesApi.ingest(uploaded.id, { scope: "workspace" });
        toast.success(`${file.name} uploaded. Processing has started.`);
      } catch (error) {
        toast.error(
          error instanceof Error
            ? error.message
            : `Unable to upload ${file.name}.`,
        );
      }
    }

    if (fileInput.current) fileInput.current.value = "";
    await refresh();
    setSubmitting(false);
  };

  const addUrl = async () => {
    if (!canAddWorkspaceSources(files.length)) {
      toast.error(getWorkspaceSourceLimitMessage());
      return;
    }
    const normalized = url.trim();
    let parsed: URL;
    try {
      parsed = new URL(normalized);
      if (!["http:", "https:"].includes(parsed.protocol))
        throw new Error("Only HTTP and HTTPS URLs are supported.");
    } catch {
      toast.error("Enter a valid public webpage URL starting with https://.");
      return;
    }

    setSubmitting(true);
    try {
      await filesApi.ingestUrl({ url: parsed.toString(), scope: "workspace" });
      setUrl("");
      toast.success("The webpage was fetched. Indexing has started.");
      await refresh();
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "We couldn't read this webpage. Check the URL and try again.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const retry = async (file: KnowledgeFile) => {
    try {
      await filesApi.ingest(file.id, { scope: "workspace" });
      toast.success(`Retry started for ${file.original_filename}.`);
      await refresh();
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : "Unable to retry ingestion.",
      );
    }
  };

  const remove = async (file: KnowledgeFile) => {
    try {
      await filesApi.delete(file.id, { scope: "workspace" });
      setFiles((current) => current.filter((item) => item.id !== file.id));
      toast.success("Source removed.");
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to remove this source.",
      );
    }
  };

  return (
    <div className="mx-auto w-full max-w-[1600px] space-y-7">
      <PageHeader
        title={
          mode === "onboarding"
            ? "Set up your workspace knowledge"
            : "Knowledge Base"
        }
        description={
          mode === "onboarding"
            ? "Add your company documents or help-center page. We'll prepare them so your AI assistant can find the right information."
            : "Manage the company documents and webpages your AI assistant uses to find relevant information."
        }
      />

      {mode === "knowledge" && (
        <div className="grid gap-3 sm:grid-cols-3">
          <Stat
            label="Total sources"
            value={files.length}
            detail="Documents and webpages"
          />
          <Stat
            label="Ready to use"
            value={completedCount}
            detail="Successfully indexed"
          />
          <Stat
            label="Needs attention"
            value={failedCount + activeCount}
            detail={`${failedCount} failed · ${activeCount} processing`}
          />
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div className="space-y-5">
          <Panel
            title="Add company knowledge"
            description={`Upload a document or provide a public webpage URL. ${files.length}/${MAX_WORKSPACE_SOURCES} sources used.`}
          >
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                void uploadFiles(event.dataTransfer.files);
              }}
              className={`flex min-h-48 flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center transition-colors ${dragging ? "border-primary bg-primary/5" : "border-border bg-muted/20"}`}
            >
              <UploadCloud className="size-9 text-primary" />
              <p className="mt-3 text-sm font-semibold">
                Drag and drop documents here
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                PDF, DOCX, TXT, CSV, XLSX, images and audio · Up to 20 MB per
                file
              </p>
              <Button
                className="mt-4"
                variant="outline"
                disabled={
                  loading || !!loadError || submitting || sourceLimitReached
                }
                onClick={() => fileInput.current?.click()}
              >
                {submitting ? (
                  <Loader2 className="mr-2 size-4 animate-spin" />
                ) : null}{" "}
                Browse files
              </Button>
              <input
                ref={fileInput}
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.csv,.xlsx,.xls,.png,.jpg,.jpeg,.webp,.wav,.mp3,.m4a,.ogg,.flac"
                className="hidden"
                onChange={(event) => {
                  if (event.target.files) void uploadFiles(event.target.files);
                }}
              />
            </div>

            <div className="mt-5 flex flex-col gap-2 sm:flex-row">
              <div className="relative min-w-0 flex-1">
                <Globe className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={url}
                  onChange={(event) => setUrl(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") void addUrl();
                  }}
                  placeholder="https://help.example.com/article"
                  className="pl-9"
                  aria-label="Public webpage URL"
                />
              </div>
              <Button
                variant="outline"
                disabled={
                  loading ||
                  !!loadError ||
                  submitting ||
                  sourceLimitReached ||
                  !url.trim()
                }
                onClick={() => void addUrl()}
              >
                <Link2 className="mr-2 size-4" /> Add webpage
              </Button>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              Only publicly accessible webpages and documents can be imported.
              Private or login-protected pages cannot be fetched.
            </p>
            <div
              role={
                loadError || (!loading && sourceLimitReached)
                  ? "alert"
                  : "status"
              }
              aria-live="polite"
              className={`mt-3 rounded-lg border px-3 py-2.5 text-xs leading-5 ${loadError || (!loading && sourceLimitReached) ? "border-destructive/25 bg-destructive/5 font-medium text-destructive" : "border-border bg-muted/30 text-muted-foreground"}`}
            >
              <p className="font-medium">
                {loading
                  ? "Checking source limit"
                  : loadError
                    ? "Source limit unavailable"
                    : sourceLimitReached
                      ? "Source limit reached"
                      : `${files.length} of ${MAX_WORKSPACE_SOURCES} sources used`}
              </p>
              <p className="mt-0.5">{sourceUsageMessage}</p>
            </div>
          </Panel>

          <Panel
            title="Knowledge sources"
            description={`${completedCount} of ${files.length} sources are ready for retrieval.`}
            action={
              <div className="relative w-full sm:w-60">
                <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search sources..."
                  className="h-9 pl-9"
                />
              </div>
            }
          >
            {loadError && (
              <p role="alert" className="mb-3 text-sm text-destructive">
                {loadError}
              </p>
            )}
            {loading ? (
              <div className="space-y-3">
                {[1, 2].map((item) => (
                  <div
                    key={item}
                    className="h-16 animate-pulse rounded-lg bg-muted"
                  />
                ))}
              </div>
            ) : visibleFiles.length === 0 ? (
              <div className="flex min-h-32 flex-col items-center justify-center text-center">
                <BookOpen className="size-7 text-muted-foreground" />
                <p className="mt-2 text-sm font-medium">
                  {query ? "No matching sources" : "No knowledge sources yet"}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Add documents or a public webpage to get started.
                </p>
              </div>
            ) : (
              <ul className="divide-y">
                {visibleFiles.map((file) => {
                  const failed = file.ingestion_status === "failed";
                  const done = file.ingestion_status === "completed";
                  const progress = done
                    ? 100
                    : Math.max(0, Math.min(99, file.ingestion_progress ?? 0));
                  const stage = file.ingestion_stage || "queued";
                  return (
                    <li
                      key={file.id}
                      className="flex gap-3 py-4 first:pt-1 last:pb-1"
                    >
                      <div className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
                        {sourceUrl(file) ? (
                          <Globe className="size-4" />
                        ) : (
                          <FileText className="size-4" />
                        )}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="truncate text-sm font-medium">
                            {file.original_filename}
                          </p>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${done ? "bg-emerald-500/10 text-emerald-600" : failed ? "bg-destructive/10 text-destructive" : "bg-amber-500/10 text-amber-600"}`}
                          >
                            {done
                              ? "Ready"
                              : failed
                                ? "Failed"
                                : file.ingestion_status === "pending"
                                  ? "Queued"
                                  : "Processing"}
                          </span>
                        </div>
                        <p className="mt-1 truncate text-xs text-muted-foreground">
                          {sourceUrl(file) ??
                            `${file.extension.replace(/^\./, "").toUpperCase()} · ${formatSize(file.size_bytes)}`}
                        </p>
                        {!done && !failed && (
                          <>
                            <div className="mt-2 flex items-center gap-2">
                              <Progress
                                value={progress}
                                className="h-1.5 flex-1"
                              />
                              <span className="text-[10px] tabular-nums text-muted-foreground">
                                {progress}%
                              </span>
                            </div>
                            <p className="mt-1 text-[11px] text-muted-foreground">
                              {stageLabels[stage] ?? "Preparing source"}
                            </p>
                          </>
                        )}
                        {failed && (
                          <p className="mt-1 text-xs text-destructive">
                            {file.ingestion_error ||
                              "We couldn't process this source."}
                          </p>
                        )}
                      </div>
                      <div className="flex shrink-0 items-center gap-1">
                        {failed && (
                          <Button
                            size="icon"
                            variant="ghost"
                            aria-label={`Retry ${file.original_filename}`}
                            onClick={() => void retry(file)}
                          >
                            <RefreshCw className="size-4" />
                          </Button>
                        )}
                        <Button
                          size="icon"
                          variant="ghost"
                          aria-label={`Remove ${file.original_filename}`}
                          onClick={() => void remove(file)}
                        >
                          <Trash2 className="size-4" />
                        </Button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </Panel>
        </div>

        <aside className="space-y-4">
          <Panel
            title="How it works"
            description="Your sources go through these steps before they are ready."
          >
            <ol className="space-y-4">
              {[
                {
                  title: "Extract content",
                  detail: "Read text from your files or webpage.",
                  icon: FileText,
                },
                {
                  title: "Split into sections",
                  detail: "Create smaller searchable passages.",
                  icon: Scissors,
                },
                {
                  title: "Generate embeddings",
                  detail: "Prepare content for semantic search.",
                  icon: Boxes,
                },
                {
                  title: "Index for retrieval",
                  detail: "Make the content available to your assistant.",
                  icon: Layers,
                },
              ].map(({ title, detail, icon: Icon }, index) => (
                <li key={title} className="flex items-start gap-3">
                  <span className="grid size-8 shrink-0 place-items-center rounded-lg border bg-background text-primary">
                    <Icon className="size-4" />
                  </span>
                  <span>
                    <span className="block text-sm font-medium">
                      {index + 1}. {title}
                    </span>
                    <span className="mt-0.5 block text-xs leading-5 text-muted-foreground">
                      {detail}
                    </span>
                  </span>
                </li>
              ))}
            </ol>
          </Panel>
          <Panel title="A useful starting point">
            <p className="text-sm leading-6 text-muted-foreground">
              Start with product guides, FAQs, refund and billing policies,
              troubleshooting instructions, and other information your support
              team uses regularly.
            </p>
          </Panel>
        </aside>
      </div>

      {mode === "onboarding" && (
        <footer className="flex flex-col-reverse gap-3 border-t pt-5 sm:flex-row sm:items-center sm:justify-between">
          <Button variant="ghost" onClick={() => router.replace("/dashboard")}>
            Skip for now
          </Button>
          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center">
            {activeCount > 0 && (
              <span className="text-xs text-muted-foreground">
                {activeCount} source(s) still processing
              </span>
            )}
            <Button onClick={() => router.replace("/dashboard")}>
              <span>Continue to workspace</span>
              <ArrowRight className="ml-2 size-4" />
            </Button>
          </div>
        </footer>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  detail,
}: {
  label: string;
  value: number;
  detail: string;
}) {
  return (
    <div className="rounded-xl border bg-card p-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-2 text-2xl font-semibold tracking-tight">{value}</p>
      <p className="mt-1 text-xs text-muted-foreground">{detail}</p>
    </div>
  );
}
