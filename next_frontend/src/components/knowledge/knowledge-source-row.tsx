import { FileText, Globe, RefreshCw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import type { KnowledgeFile } from "@/lib/api/services/files";
import {
  formatKnowledgeFileSize,
  getKnowledgeSourceUrl,
  KNOWLEDGE_STAGE_LABELS,
} from "@/lib/knowledge/knowledge-source-utils";

type KnowledgeSourceRowProps = {
  file: KnowledgeFile;
  onRetry: (file: KnowledgeFile) => void;
  onRemove: (file: KnowledgeFile) => void;
};

export function KnowledgeSourceRow({
  file,
  onRetry,
  onRemove,
}: KnowledgeSourceRowProps) {
  const failed = file.ingestion_status === "failed";
  const done = file.ingestion_status === "completed";
  const progress = done
    ? 100
    : Math.max(0, Math.min(99, file.ingestion_progress ?? 0));
  const stage = file.ingestion_stage || "queued";
  const sourceUrl = getKnowledgeSourceUrl(file);
  const handleRetry = () => onRetry(file);
  const handleRemove = () => onRemove(file);

  return (
    <li className="flex gap-3 py-4 first:pt-1 last:pb-1">
      <div className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
        {sourceUrl ? (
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
          {sourceUrl ??
            `${file.extension.replace(/^\./, "").toUpperCase()} · ${formatKnowledgeFileSize(file.size_bytes)}`}
        </p>
        {!done && !failed && (
          <>
            <div className="mt-2 flex items-center gap-2">
              <Progress value={progress} className="h-1.5 flex-1" />
              <span className="text-[10px] tabular-nums text-muted-foreground">
                {progress}%
              </span>
            </div>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {KNOWLEDGE_STAGE_LABELS[stage] ?? "Preparing source"}
            </p>
          </>
        )}
        {failed && (
          <p className="mt-1 text-xs text-destructive">
            {file.ingestion_error || "We couldn't process this source."}
          </p>
        )}
      </div>
      <div className="flex shrink-0 items-center gap-1">
        {failed && (
          <Button
            size="icon"
            variant="ghost"
            aria-label={`Retry ${file.original_filename}`}
            onClick={handleRetry}
          >
            <RefreshCw className="size-4" />
          </Button>
        )}
        <Button
          size="icon"
          variant="ghost"
          aria-label={`Remove ${file.original_filename}`}
          onClick={handleRemove}
        >
          <Trash2 className="size-4" />
        </Button>
      </div>
    </li>
  );
}
