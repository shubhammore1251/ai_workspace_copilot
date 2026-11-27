"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type KeyboardEvent,
} from "react";
import { useRouter } from "next/navigation";
import { authApi } from "@/lib/api/services/auth";
import { toast } from "sonner";
import {
  BookOpen,
  Check,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  File,
  FileText,
  FileUp,
  Globe,
  HelpCircle,
  Loader2,
  Link2,
  RotateCw,
  ScrollText,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Wrench,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";
import { filesApi, type KnowledgeFile } from "@/lib/api/services/files";
import {
  ACCEPTED_KNOWLEDGE_EXTENSIONS,
  ACTIVE_KNOWLEDGE_STATUSES,
  formatKnowledgeFileSize,
  getKnowledgeSourceName,
  getKnowledgeSourceUrl,
  KNOWLEDGE_STAGE_LABELS,
  MAX_KNOWLEDGE_FILE_SIZE,
} from "@/lib/knowledge/knowledge-source-utils";

import {
  canAddWorkspaceSources,
  getWorkspaceSourceLimitMessage,
  MAX_WORKSPACE_SOURCES,
} from "@/lib/knowledge/workspace-source-limit";
import { BrandMark } from "../shared/brand-mark";

const categories = [
  {
    icon: BookOpen,
    title: "Product documentation",
    description: "Features, setup guides and product information",
  },
  {
    icon: HelpCircle,
    title: "FAQs and support guides",
    description: "Common customer questions and answers",
  },
  {
    icon: ScrollText,
    title: "Company policies",
    description: "Refunds, billing and service policies",
  },
  {
    icon: Wrench,
    title: "Troubleshooting guides",
    description: "Known issues and resolution steps",
  },
  {
    icon: FileText,
    title: "Internal documentation",
    description: "Processes and team reference material",
  },
];

export function KnowledgeOnboarding() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<KnowledgeFile[]>([]);
  const fileIdsRef = useRef<string[]>([]);
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  // Onboarding starts with a clean, session-local list. Existing workspace
  // knowledge remains available in the regular Knowledge page after setup.
  const refresh = useCallback(async () => {
    const ids = fileIdsRef.current;
    if (!ids.length) {
      setLoading(false);
      return;
    }
    try {
      const result = await Promise.all(
        ids.map((id) => filesApi.detail(id, { scope: "workspace" })),
      );
      setFiles(result);
    } catch (error) {
      setErrors([
        error instanceof Error
          ? error.message
          : "Unable to refresh onboarding uploads.",
      ]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const hasActiveJobs = files.some((file) =>
    ACTIVE_KNOWLEDGE_STATUSES.has(file.ingestion_status),
  );

  useEffect(() => {
    if (!hasActiveJobs) return;
    const timer = window.setInterval(() => void refresh(), 2500);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, refresh]);

  const completedCount = files.filter(
    (file) => file.ingestion_status === "completed",
  ).length;
  const failedCount = files.filter(
    (file) => file.ingestion_status === "failed",
  ).length;
  const activeCount = files.filter((file) =>
    ACTIVE_KNOWLEDGE_STATUSES.has(file.ingestion_status),
  ).length;
  const busy = submitting || activeCount > 0;
  const sourceLimitReached = !canAddWorkspaceSources(files.length);
  const sourceUsageMessage = loading
    ? "Checking your workspace source usage..."
    : sourceLimitReached
      ? `You have reached the maximum of ${MAX_WORKSPACE_SOURCES} knowledge sources. Remove an existing source before adding another.`
      : `${files.length}/${MAX_WORKSPACE_SOURCES} sources used. You can add ${MAX_WORKSPACE_SOURCES - files.length} more ${MAX_WORKSPACE_SOURCES - files.length === 1 ? "source" : "sources"}. Upload documents or add public webpage URLs to make them available to your AI assistant.`;

  const uploadFiles = async (selected: FileList | File[]) => {
    const selectedFiles = Array.from(selected);
    if (!selectedFiles.length || submitting) return;

    setSubmitting(true);
    const validationErrors: string[] = [];
    let currentSourceCount = files.length;

    for (const file of selectedFiles) {
      if (!canAddWorkspaceSources(currentSourceCount)) {
        validationErrors.push(getWorkspaceSourceLimitMessage());
        break;
      }
      const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
      if (!ACCEPTED_KNOWLEDGE_EXTENSIONS.has(extension)) {
        validationErrors.push(`${file.name}: Unsupported file format.`);
        continue;
      }
      if (file.size <= 0 || file.size > MAX_KNOWLEDGE_FILE_SIZE) {
        validationErrors.push(
          `${file.name}: File must be between 1 byte and 20 MB.`,
        );
        continue;
      }

      try {
        const form = new FormData();
        form.append("file", file);
        form.append("scope", "workspace");
        const uploaded = await filesApi.upload(form);
        currentSourceCount += 1;
        fileIdsRef.current = [...fileIdsRef.current, uploaded.id];
        setFiles((current) => [...current, uploaded]);
        await filesApi.ingest(uploaded.id, { scope: "workspace" });
      } catch (error) {
        validationErrors.push(
          `${file.name}: ${error instanceof Error ? error.message : "Upload or ingestion could not be started."}`,
        );
      }
    }

    setErrors(validationErrors);
    if (inputRef.current) inputRef.current.value = "";
    await refresh();
    setSubmitting(false);
  };

  const addUrl = async () => {
    if (!canAddWorkspaceSources(files.length)) {
      setErrors([getWorkspaceSourceLimitMessage()]);
      return;
    }
    const normalized = url.trim();
    let parsed: URL;

    try {
      parsed = new URL(normalized);
      if (!["http:", "https:"].includes(parsed.protocol)) throw new Error();
    } catch {
      setErrors(["Enter a valid public webpage URL starting with https://."]);
      return;
    }

    setSubmitting(true);
    setErrors([]);
    try {
      const created = await filesApi.ingestUrl({
        url: parsed.toString(),
        scope: "workspace",
      });
      fileIdsRef.current = [...fileIdsRef.current, created.id];
      setFiles((current) => [...current, created]);
      setUrl("");
      await refresh();
    } catch (error) {
      setErrors([
        error instanceof Error
          ? error.message
          : "We couldn't fetch this webpage. Check that it is publicly accessible.",
      ]);
    } finally {
      setSubmitting(false);
    }
  };

  const retry = async (file: KnowledgeFile) => {
    setSubmitting(true);
    try {
      await filesApi.ingest(file.id, { scope: "workspace" });
      await refresh();
    } catch (error) {
      setErrors([
        error instanceof Error
          ? error.message
          : `Unable to retry ${getKnowledgeSourceName(file)}.`,
      ]);
    } finally {
      setSubmitting(false);
    }
  };

  const remove = async (file: KnowledgeFile) => {
    try {
      await filesApi.delete(file.id, { scope: "workspace" });
      fileIdsRef.current = fileIdsRef.current.filter((id) => id !== file.id);
      setFiles((current) => current.filter((item) => item.id !== file.id));
    } catch (error) {
      setErrors([
        error instanceof Error
          ? error.message
          : `Unable to remove ${getKnowledgeSourceName(file)}.`,
      ]);
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(true);
  };
  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
  };
  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    void uploadFiles(event.dataTransfer.files);
  };
  const handleFileInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    if (event.target.files) void uploadFiles(event.target.files);
  };
  const handleUrlChange = (event: ChangeEvent<HTMLInputElement>) =>
    setUrl(event.target.value);
  const handleUrlKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") void addUrl();
  };
  const handleBrowseFiles = () => inputRef.current?.click();
  const handleAddUrlClick = () => void addUrl();
  const handleRetry = (file: KnowledgeFile) => () => void retry(file);
  const handleRemove = (file: KnowledgeFile) => () => void remove(file);
  const [leavingOnboarding, setLeavingOnboarding] = useState(false);
  const handleReturnToDashboard = async (action: "skip" | "complete") => {
    if (leavingOnboarding) return;
    setLeavingOnboarding(true);
    try {
      if (action === "skip") await authApi.skipOnboarding();
      else await authApi.completeOnboarding();
      router.replace("/dashboard");
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to save onboarding status.",
      );
      setLeavingOnboarding(false);
    }
  };

  const orderedFiles = useMemo(
    () => [...files].sort((a, b) => b.created_at.localeCompare(a.created_at)),
    [files],
  );

  return (
    <main className="min-h-screen bg-background">
      <header className="border-b border-border/70 bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-2.5">
            <BrandMark size={36} className="shrink-0 rounded-xl" />
            <div>
              <p className="text-sm font-semibold tracking-tight">
                Support Copilot
              </p>
              <p className="text-[11px] text-muted-foreground">
                Workspace setup
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
            <span className="hidden sm:inline">Workspace setup</span>
            <ChevronRight className="size-3.5" />
            <span className="text-foreground">Company knowledge</span>
            <span className="ml-2 rounded-full bg-primary/10 px-2.5 py-1 text-primary">
              Step 2 of 2
            </span>
          </div>
        </div>
      </header>

      <div className="mx-auto w-full max-w-6xl px-5 pb-10 pt-8 sm:px-8 sm:pt-10">
        <section className="max-w-3xl">
          <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/5 px-3 py-1.5 text-xs font-medium text-primary">
            <CheckCircle2 className="size-3.5" /> Account created successfully
          </div>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            Give your AI the knowledge
            <br className="hidden sm:block" /> to support your customers.
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground sm:text-base">
            Add your help-center articles, product documentation and company
            policies. Your support assistant will use this information to
            prepare more accurate, grounded responses for your team to review.
          </p>
        </section>

        <div className="mt-8 grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
          <div className="min-w-0 space-y-5">
            <section
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              className={cn(
                "relative flex min-h-[230px] flex-col items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed px-6 py-8 text-center transition-colors",
                isDragging
                  ? "border-primary bg-primary/5"
                  : "border-border bg-card hover:border-primary/50 hover:bg-muted/20",
              )}
            >
              <div className="absolute right-0 top-0 size-40 rounded-full bg-primary/5 blur-3xl" />
              <div className="relative flex size-14 items-center justify-center rounded-2xl border border-primary/15 bg-primary/10 text-primary">
                <UploadCloud className="size-7" />
              </div>
              <h2 className="relative mt-4 text-lg font-semibold tracking-tight">
                {isDragging
                  ? "Drop your documents here"
                  : "Upload your company documents"}
              </h2>
              <p className="relative mt-1.5 text-sm text-muted-foreground">
                Drag and drop files here, or browse your computer
              </p>
              <Button
                type="button"
                className="relative mt-4 gap-2"
                disabled={loading || submitting || sourceLimitReached}
                onClick={handleBrowseFiles}
              >
                {submitting ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <FileUp className="size-4" />
                )}
                Browse files
              </Button>
              <input
                ref={inputRef}
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.csv,.xlsx,.xls,.png,.jpg,.jpeg,.webp"
                className="sr-only"
                aria-label="Choose documents to upload"
                onChange={handleFileInputChange}
              />
              <p className="relative mt-3 text-xs text-muted-foreground">
                PDF, DOCX, TXT, CSV, XLSX, images · Maximum 20 MB per file
              </p>
              <div
                role={!loading && sourceLimitReached ? "alert" : "status"}
                aria-live="polite"
                className={`relative mt-3 rounded-lg border px-3 py-2.5 text-xs leading-5 ${!loading && sourceLimitReached ? "border-destructive/25 bg-destructive/5 font-medium text-destructive" : "border-border bg-muted/30 text-muted-foreground"}`}
              >
                <p className="font-medium">
                  {loading
                    ? "Checking source limit"
                    : sourceLimitReached
                      ? "Source limit reached"
                      : `${files.length} of ${MAX_WORKSPACE_SOURCES} sources used`}
                </p>
                <p className="mt-0.5">{sourceUsageMessage}</p>
              </div>
            </section>

            <section className="rounded-2xl border border-border bg-card p-4 sm:p-5">
              <div className="flex flex-col gap-3 sm:flex-row">
                <div className="relative min-w-0 flex-1">
                  <Globe className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    value={url}
                    onChange={handleUrlChange}
                    onKeyDown={handleUrlKeyDown}
                    placeholder="https://help.example.com/article"
                    className="pl-9"
                    aria-label="Public webpage URL"
                  />
                </div>
                <Button
                  variant="outline"
                  disabled={
                    loading || submitting || sourceLimitReached || !url.trim()
                  }
                  onClick={handleAddUrlClick}
                >
                  {submitting ? (
                    <Loader2 className="mr-2 size-4 animate-spin" />
                  ) : (
                    <Link2 className="mr-2 size-4" />
                  )}
                  Add webpage
                </Button>
              </div>
              <p className="mt-2 text-xs text-muted-foreground">
                Only publicly accessible webpages and documents can be imported.
                Private or login-protected pages cannot be fetched.
              </p>
            </section>

            {errors.length > 0 && (
              <div
                role="alert"
                className="rounded-xl border border-destructive/20 bg-destructive/5 p-4"
              >
                <div className="flex items-center gap-2 text-sm font-medium text-destructive">
                  <CircleAlert className="size-4" /> Some sources need attention
                </div>
                <ul className="mt-2 space-y-1">
                  {errors.map((error) => (
                    <li
                      key={error}
                      className="break-words text-xs text-muted-foreground"
                    >
                      {error}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <section className="overflow-hidden rounded-2xl border border-border bg-card">
              <div className="flex flex-col gap-2 border-b border-border px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-sm font-semibold">
                    Company knowledge sources
                  </h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {completedCount} of {files.length} sources ready for your AI
                    assistant
                  </p>
                </div>
                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="rounded-full bg-muted px-2.5 py-1 text-muted-foreground">
                    {files.length} total
                  </span>
                  <span className="rounded-full bg-emerald-500/10 px-2.5 py-1 text-emerald-600 dark:text-emerald-400">
                    {completedCount} ready
                  </span>
                  {failedCount > 0 && (
                    <span className="rounded-full bg-destructive/10 px-2.5 py-1 text-destructive">
                      {failedCount} failed
                    </span>
                  )}
                </div>
              </div>

              {loading ? (
                <div className="flex min-h-36 items-center justify-center gap-2 text-sm text-muted-foreground">
                  <Loader2 className="size-4 animate-spin" /> Loading your
                  sources...
                </div>
              ) : orderedFiles.length === 0 ? (
                <div className="flex flex-col items-center justify-center px-5 py-10 text-center">
                  <div className="flex size-12 items-center justify-center rounded-xl bg-muted text-muted-foreground">
                    <FileText className="size-5" />
                  </div>
                  <p className="mt-3 text-sm font-medium">
                    No documents added yet
                  </p>
                  <p className="mt-1 max-w-sm text-xs leading-5 text-muted-foreground">
                    Your uploaded documents and webpages will appear here with
                    their real processing status.
                  </p>
                </div>
              ) : (
                <ul className="divide-y divide-border" aria-live="polite">
                  {orderedFiles.map((file) => {
                    const done = file.ingestion_status === "completed";
                    const failed = file.ingestion_status === "failed";
                    const active = ACTIVE_KNOWLEDGE_STATUSES.has(
                      file.ingestion_status,
                    );
                    const progress = done
                      ? 100
                      : Math.max(0, Math.min(99, file.ingestion_progress ?? 0));
                    const isUrl = Boolean(getKnowledgeSourceUrl(file));
                    return (
                      <li
                        key={file.id}
                        className="flex min-w-0 items-center gap-3 px-4 py-4 sm:px-5"
                      >
                        <div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                          {isUrl ? (
                            <Globe className="size-5" />
                          ) : (
                            <File className="size-5" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="max-w-full truncate text-sm font-medium">
                              {getKnowledgeSourceName(file)}
                            </p>
                            <span
                              className={cn(
                                "inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium",
                                done
                                  ? "bg-emerald-500/10 text-emerald-600"
                                  : failed
                                    ? "bg-destructive/10 text-destructive"
                                    : "bg-amber-500/10 text-amber-600",
                              )}
                            >
                              {active ? (
                                <Loader2 className="size-3 animate-spin" />
                              ) : done ? (
                                <Check className="size-3" />
                              ) : (
                                <CircleAlert className="size-3" />
                              )}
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
                            {isUrl
                              ? getKnowledgeSourceUrl(file)
                              : `${file.extension.replace(/^\./, "").toUpperCase()} · ${formatKnowledgeFileSize(file.size_bytes)}`}
                          </p>
                          {active && (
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
                                {KNOWLEDGE_STAGE_LABELS[file.ingestion_stage] ??
                                  "Preparing source"}
                              </p>
                            </>
                          )}
                          {failed && (
                            <p className="mt-1 break-words text-xs text-destructive">
                              {file.ingestion_error ||
                                "We couldn't process this source."}
                            </p>
                          )}
                        </div>
                        <div className="flex shrink-0 items-center gap-1">
                          {failed && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="size-8"
                              aria-label={`Retry ${getKnowledgeSourceName(file)}`}
                              onClick={handleRetry(file)}
                            >
                              <RotateCw className="size-4" />
                            </Button>
                          )}
                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8 text-muted-foreground hover:text-destructive"
                            aria-label={`Remove ${getKnowledgeSourceName(file)}`}
                            onClick={handleRemove(file)}
                          >
                            <X className="size-4" />
                          </Button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>
          </div>

          <aside className="space-y-5">
            <section className="rounded-2xl border border-border bg-card p-5">
              <div className="flex items-center gap-2">
                <div className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <BookOpen className="size-4" />
                </div>
                <h2 className="text-sm font-semibold">Recommended documents</h2>
              </div>
              <p className="mt-2 text-xs leading-5 text-muted-foreground">
                Start with the information your support team uses most often.
              </p>
              <ul className="mt-4 space-y-4">
                {categories.map(({ icon: Icon, title, description }) => (
                  <li key={title} className="flex items-start gap-3">
                    <div className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                      <Icon className="size-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-medium">{title}</p>
                      <p className="mt-0.5 text-xs leading-5 text-muted-foreground">
                        {description}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </section>

            <section className="rounded-2xl border border-primary/15 bg-primary/[0.035] p-5">
              <div className="flex items-center gap-2">
                <ShieldCheck className="size-5 text-primary" />
                <h2 className="text-sm font-semibold">
                  Your knowledge stays organized
                </h2>
              </div>
              <p className="mt-3 text-xs leading-5 text-muted-foreground">
                Documents added here become workspace-level company knowledge,
                subject to your workspace's ownership and authorization rules.
              </p>
              <div className="mt-4 border-t border-primary/10 pt-4">
                <p className="text-xs font-medium">
                  Company knowledge vs. conversation files
                </p>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">
                  Documents uploaded here are intended for reuse across eligible
                  support conversations. Files attached inside a conversation
                  remain associated with that conversation.
                </p>
              </div>
            </section>

            <section className="rounded-2xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold">Upload summary</h2>
                <FileUp className="size-4 text-muted-foreground" />
              </div>
              <div className="mt-4 space-y-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Total sources</span>
                  <span className="font-medium tabular-nums">
                    {files.length}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Ready</span>
                  <span className="font-medium tabular-nums text-emerald-600 dark:text-emerald-400">
                    {completedCount}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">In progress</span>
                  <span className="font-medium tabular-nums">
                    {activeCount}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Failed</span>
                  <span className="font-medium tabular-nums text-destructive">
                    {failedCount}
                  </span>
                </div>
              </div>
            </section>
          </aside>
        </div>

        <footer className="mt-8 flex flex-col-reverse gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
          <Button
            variant="ghost"
            disabled={leavingOnboarding}
            onClick={() => void handleReturnToDashboard("skip")}
          >
            Skip for now
          </Button>
          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center">
            {busy && (
              <p className="text-xs text-muted-foreground">
                {submitting
                  ? "Adding your sources..."
                  : `${activeCount} source(s) still processing`}
              </p>
            )}
            <Button
              disabled={leavingOnboarding}
              onClick={() => void handleReturnToDashboard("complete")}
              className="gap-2"
            >
              Continue to workspace <ChevronRight className="size-4" />
            </Button>
          </div>
        </footer>
      </div>
    </main>
  );
}
