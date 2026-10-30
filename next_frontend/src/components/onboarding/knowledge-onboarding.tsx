"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  BookOpen,
  Check,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  File,
  FileText,
  FileUp,
  HelpCircle,
  Loader2,
  RotateCw,
  ScrollText,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Wrench,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

type UploadStatus = "uploading" | "processing" | "completed" | "failed";

type UploadItem = {
  id: string;
  file: File;
  status: UploadStatus;
  progress: number;
};

const MAX_FILE_SIZE = 25 * 1024 * 1024;

const ACCEPTED_EXTENSIONS = [
  "pdf",
  "doc",
  "docx",
  "txt",
  "md",
  "csv",
  "xlsx",
  "xls",
];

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

const statusMeta: Record<
  UploadStatus,
  { label: string; className: string }
> = {
  uploading: {
    label: "Uploading",
    className: "bg-blue-500/10 text-blue-600 dark:text-blue-400",
  },
  processing: {
    label: "Processing",
    className: "bg-amber-500/10 text-amber-600 dark:text-amber-400",
  },
  completed: {
    label: "Ready",
    className: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
  },
  failed: {
    label: "Failed",
    className: "bg-destructive/10 text-destructive",
  },
};

function formatFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getFileExtension(file: File) {
  return file.name.split(".").pop()?.toUpperCase() || "FILE";
}

function getFileIcon(file: File) {
  const extension = getFileExtension(file);

  return ["PDF", "DOC", "DOCX", "TXT", "MD"].includes(extension)
    ? FileText
    : File;
}

export function KnowledgeOnboarding() {
  const router = useRouter();

  const inputRef = useRef<HTMLInputElement>(null);
  const timersRef = useRef<Map<string, ReturnType<typeof setInterval>>>(
    new Map(),
  );

  const [items, setItems] = useState<UploadItem[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  useEffect(() => {
    return () => {
      timersRef.current.forEach((timer) => clearInterval(timer));
      timersRef.current.clear();
    };
  }, []);

  const stopTimer = useCallback((id: string) => {
    const timer = timersRef.current.get(id);

    if (timer) {
      clearInterval(timer);
      timersRef.current.delete(id);
    }
  }, []);

  const simulateUpload = useCallback(
    (id: string, shouldFail = false) => {
      stopTimer(id);

      const timer = setInterval(() => {
        setItems((currentItems) =>
          currentItems.map((item) => {
            if (item.id !== id) return item;

            if (item.status === "uploading") {
              const nextProgress = Math.min(
                100,
                item.progress + 12 + Math.random() * 18,
              );

              if (shouldFail && nextProgress >= 60) {
                stopTimer(id);

                return {
                  ...item,
                  progress: nextProgress,
                  status: "failed",
                };
              }

              if (nextProgress >= 100) {
                return {
                  ...item,
                  progress: 100,
                  status: "processing",
                };
              }

              return {
                ...item,
                progress: nextProgress,
              };
            }

            if (item.status === "processing") {
              stopTimer(id);

              return {
                ...item,
                status: "completed",
              };
            }

            return item;
          }),
        );
      }, 450);

      timersRef.current.set(id, timer);
    },
    [stopTimer],
  );

  const addFiles = useCallback(
    (fileList: FileList | null) => {
      if (!fileList?.length) return;

      const selectedFiles = Array.from(fileList);
      const validFiles: File[] = [];
      const validationErrors: string[] = [];

      for (const file of selectedFiles) {
        const extension = file.name.split(".").pop()?.toLowerCase();

        if (!extension || !ACCEPTED_EXTENSIONS.includes(extension)) {
          validationErrors.push(
            `${file.name}: Unsupported file format.`,
          );
          continue;
        }

        if (file.size > MAX_FILE_SIZE) {
          validationErrors.push(
            `${file.name}: File exceeds the 25 MB limit.`,
          );
          continue;
        }

        validFiles.push(file);
      }

      setErrors(validationErrors);

      if (!validFiles.length) return;

      const newItems: UploadItem[] = validFiles.map((file) => ({
        id: crypto.randomUUID(),
        file,
        status: "uploading",
        progress: 0,
      }));

      setItems((current) => [...current, ...newItems]);

      newItems.forEach((item) => {
        simulateUpload(item.id, /fail/i.test(item.file.name));
      });
    },
    [simulateUpload],
  );

  const retryUpload = (id: string) => {
    setItems((current) =>
      current.map((item) =>
        item.id === id
          ? {
              ...item,
              status: "uploading",
              progress: 0,
            }
          : item,
      ),
    );

    simulateUpload(id);
  };

  const removeFile = (id: string) => {
    stopTimer(id);

    setItems((current) => current.filter((item) => item.id !== id));
  };

  const uploadingCount = items.filter(
    (item) => item.status === "uploading",
  ).length;

  const processingCount = items.filter(
    (item) => item.status === "processing",
  ).length;

  const completedCount = items.filter(
    (item) => item.status === "completed",
  ).length;

  const failedCount = items.filter(
    (item) => item.status === "failed",
  ).length;

  const busy = uploadingCount > 0 || processingCount > 0;

  return (
    <main className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border/70 bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-2.5">
            <div className="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground">
              <Sparkles className="size-5" />
            </div>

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

      <div className="mx-auto max-w-6xl px-5 pb-12 pt-10 sm:px-8 sm:pt-14">
        {/* Introduction */}
        <section className="max-w-3xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/5 px-3 py-1.5 text-xs font-medium text-primary">
            <CheckCircle2 className="size-3.5" />
            Account created successfully
          </div>

          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            Give your AI the knowledge
            <br className="hidden sm:block" /> to support your customers.
          </h1>

          <p className="mt-4 max-w-2xl text-sm leading-6 text-muted-foreground sm:text-base">
            Add your help-center articles, product documentation and company
            policies. Your support assistant will use this information to
            prepare more accurate, grounded responses for your team to review.
          </p>
        </section>

        {/* Main content */}
        <div className="mt-10 grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-5">
            {/* Upload area */}
            <section
              onDragOver={(event) => {
                event.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={(event) => {
                event.preventDefault();
                setIsDragging(false);
              }}
              onDrop={(event) => {
                event.preventDefault();
                setIsDragging(false);
                addFiles(event.dataTransfer.files);
              }}
              className={cn(
                "relative flex min-h-[280px] flex-col items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors",
                isDragging
                  ? "border-primary bg-primary/5"
                  : "border-border bg-card hover:border-primary/50 hover:bg-muted/20",
              )}
            >
              <div className="absolute right-0 top-0 size-40 rounded-full bg-primary/5 blur-3xl" />

              <div className="relative flex size-16 items-center justify-center rounded-2xl border border-primary/15 bg-primary/10 text-primary">
                <UploadCloud className="size-8" />
              </div>

              <h2 className="relative mt-5 text-lg font-semibold tracking-tight">
                {isDragging
                  ? "Drop your documents here"
                  : "Upload your company documents"}
              </h2>

              <p className="relative mt-2 text-sm text-muted-foreground">
                Drag and drop files here, or browse your computer
              </p>

              <Button
                type="button"
                className="relative mt-6 gap-2"
                onClick={() => inputRef.current?.click()}
              >
                <FileUp className="size-4" />
                Browse files
              </Button>

              <input
                ref={inputRef}
                type="file"
                multiple
                accept=".pdf,.doc,.docx,.txt,.md,.csv,.xlsx,.xls"
                className="sr-only"
                aria-label="Choose documents to upload"
                onChange={(event) => {
                  addFiles(event.target.files);
                  event.target.value = "";
                }}
              />

              <p className="relative mt-4 text-xs text-muted-foreground">
                PDF, DOC, DOCX, TXT, MD, CSV, XLSX and XLS
              </p>

              <p className="relative mt-1 text-xs text-muted-foreground">
                Maximum file size: 25 MB per file
              </p>
            </section>

            {/* Validation errors */}
            {errors.length > 0 && (
              <div
                role="alert"
                className="rounded-xl border border-destructive/20 bg-destructive/5 p-4"
              >
                <div className="flex items-center gap-2 text-sm font-medium text-destructive">
                  <CircleAlert className="size-4" />
                  Some files couldn't be added
                </div>

                <ul className="mt-2 space-y-1">
                  {errors.map((error) => (
                    <li
                      key={error}
                      className="text-xs text-muted-foreground"
                    >
                      {error}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Selected files */}
            <section className="overflow-hidden rounded-2xl border border-border bg-card">
              <div className="flex flex-col gap-3 border-b border-border px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-sm font-semibold">
                    Selected documents
                  </h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    Documents being added to company knowledge
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-xs">
                  {items.length > 0 && (
                    <>
                      <span className="rounded-full bg-muted px-2.5 py-1 text-muted-foreground">
                        {items.length} total
                      </span>

                      <span className="rounded-full bg-emerald-500/10 px-2.5 py-1 text-emerald-600 dark:text-emerald-400">
                        {completedCount} ready
                      </span>

                      {failedCount > 0 && (
                        <span className="rounded-full bg-destructive/10 px-2.5 py-1 text-destructive">
                          {failedCount} failed
                        </span>
                      )}
                    </>
                  )}
                </div>
              </div>

              {items.length === 0 ? (
                <div className="flex flex-col items-center justify-center px-5 py-12 text-center">
                  <div className="flex size-12 items-center justify-center rounded-xl bg-muted text-muted-foreground">
                    <FileText className="size-5" />
                  </div>

                  <p className="mt-3 text-sm font-medium">
                    No documents selected
                  </p>

                  <p className="mt-1 max-w-sm text-xs leading-5 text-muted-foreground">
                    Uploaded documents will appear here with their processing
                    status. You can also continue and add them later.
                  </p>

                  <Button
                    variant="outline"
                    size="sm"
                    className="mt-4"
                    onClick={() => inputRef.current?.click()}
                  >
                    Select documents
                  </Button>
                </div>
              ) : (
                <ul className="divide-y divide-border" aria-live="polite">
                  {items.map((item) => {
                    const Icon = getFileIcon(item.file);
                    const status = statusMeta[item.status];

                    return (
                      <li
                        key={item.id}
                        className="flex min-w-0 items-center gap-3 px-4 py-4 sm:px-5"
                      >
                        <div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                          <Icon className="size-5" />
                        </div>

                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="max-w-full truncate text-sm font-medium">
                              {item.file.name}
                            </p>

                            <span
                              className={cn(
                                "inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium",
                                status.className,
                              )}
                            >
                              {item.status === "uploading" ||
                              item.status === "processing" ? (
                                <Loader2 className="size-3 animate-spin" />
                              ) : item.status === "completed" ? (
                                <Check className="size-3" />
                              ) : (
                                <CircleAlert className="size-3" />
                              )}

                              {status.label}
                            </span>
                          </div>

                          <p className="mt-1 text-xs text-muted-foreground">
                            {getFileExtension(item.file)} ·{" "}
                            {formatFileSize(item.file.size)}
                          </p>

                          {item.status === "uploading" && (
                            <div className="mt-2 flex items-center gap-2">
                              <Progress
                                value={item.progress}
                                className="h-1.5 flex-1"
                                aria-label={`Uploading ${item.file.name}`}
                              />

                              <span className="text-[10px] tabular-nums text-muted-foreground">
                                {Math.round(item.progress)}%
                              </span>
                            </div>
                          )}

                          {item.status === "processing" && (
                            <p className="mt-1 text-[11px] text-muted-foreground">
                              Preparing document for knowledge retrieval...
                            </p>
                          )}

                          {item.status === "failed" && (
                            <p className="mt-1 text-[11px] text-destructive">
                              Upload interrupted. Please try again.
                            </p>
                          )}
                        </div>

                        <div className="flex shrink-0 items-center gap-1">
                          {item.status === "failed" && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="size-8"
                              aria-label={`Retry ${item.file.name}`}
                              onClick={() => retryUpload(item.id)}
                            >
                              <RotateCw className="size-4" />
                            </Button>
                          )}

                          <Button
                            variant="ghost"
                            size="icon"
                            className="size-8 text-muted-foreground hover:text-destructive"
                            aria-label={`Remove ${item.file.name}`}
                            onClick={() => removeFile(item.id)}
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

            {/* Demo notice */}
            <div className="flex items-start gap-2 rounded-xl border border-dashed border-border bg-muted/30 px-4 py-3">
              <CircleAlert className="mt-0.5 size-4 shrink-0 text-muted-foreground" />

              <p className="text-xs leading-5 text-muted-foreground">
                Prototype mode: file uploads and processing are simulated in
                your browser. Documents are not saved or indexed yet. Actual
                document ingestion will be connected during API integration.
              </p>
            </div>
          </div>

          {/* Right information panel */}
          <aside className="space-y-5">
            <section className="rounded-2xl border border-border bg-card p-5">
              <div className="flex items-center gap-2">
                <div className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <BookOpen className="size-4" />
                </div>

                <h2 className="text-sm font-semibold">
                  Recommended documents
                </h2>
              </div>

              <p className="mt-2 text-xs leading-5 text-muted-foreground">
                Start with the information your support team uses most often.
              </p>

              <ul className="mt-5 space-y-4">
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
                  Documents uploaded here are intended for reuse across
                  eligible support conversations. Files attached inside a
                  conversation remain associated with that conversation.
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
                  <span className="text-muted-foreground">Total documents</span>
                  <span className="font-medium tabular-nums">
                    {items.length}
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
                    {uploadingCount + processingCount}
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

        {/* Footer actions */}
        <footer className="mt-10 flex flex-col-reverse gap-4 border-t border-border pt-6 sm:flex-row sm:items-center sm:justify-between">
          <Button
            variant="ghost"
            onClick={() => router.push("/dashboard")}
          >
            Skip for now
          </Button>

          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center">
            {busy && (
              <p className="text-xs text-muted-foreground">
                {uploadingCount > 0
                  ? `${uploadingCount} file(s) uploading`
                  : "Processing documents..."}
              </p>
            )}

            <Button
              onClick={() => router.push("/dashboard")}
              className="gap-2"
            >
              Continue to workspace
              <ChevronRight className="size-4" />
            </Button>
          </div>
        </footer>
      </div>
    </main>
  );
}