import { FileText, SearchX } from "lucide-react";
import { EmptyState } from "./primitives";

export interface Citation {
  document: string;
  excerpt: string;
  reference: string;
  score?: number;
}

export function SourceList({ sources, emptyText }: { sources: Citation[]; emptyText?: string }) {
  if (!sources.length)
    return (
      <EmptyState
        icon={<SearchX className="h-5 w-5" />}
        title="No relevant evidence retrieved"
        description={emptyText ?? "No indexed documents matched this request. Any draft should be treated as unsupported and reviewed carefully."}
      />
    );
  return (
    <ul className="space-y-3">
      {sources.map((s, i) => (
        <li key={i} className="rounded-xl border bg-surface/50 p-3">
          <div className="flex items-center justify-between gap-2">
            <p className="flex min-w-0 items-center gap-2 text-sm font-medium">
              <span className="grid h-5 w-5 shrink-0 place-items-center rounded bg-info-soft text-[10px] font-semibold text-primary">{i + 1}</span>
              <FileText className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
              <span className="truncate">{s.document}</span>
            </p>
            {s.score !== undefined && <span className="shrink-0 text-[11px] text-muted-foreground">relevance {s.score.toFixed(2)}</span>}
          </div>
          <p className="mt-2 border-l-2 border-primary/40 pl-3 text-sm text-muted-foreground">"{s.excerpt}"</p>
          <p className="mt-2 text-[11px] text-muted-foreground">{s.reference}</p>
        </li>
      ))}
    </ul>
  );
}

export function CitationChips({ sources, onSelect }: { sources: Citation[]; onSelect?: (i: number) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {sources.map((s, i) => (
        <button
          key={i}
          onClick={() => onSelect?.(i)}
          className="inline-flex items-center gap-1.5 rounded-md border bg-card px-2 py-1 text-xs hover:bg-muted"
        >
          <span className="grid h-4 w-4 place-items-center rounded bg-info-soft text-[10px] font-semibold text-primary">{i + 1}</span>
          <span className="max-w-[180px] truncate">{s.document}</span>
        </button>
      ))}
    </div>
  );
}
