import { ChevronDown, ExternalLink, Globe2, SearchX } from "lucide-react";
import { EmptyState } from "./primitives";

export interface Citation {
  document: string;
  excerpt: string;
  reference: string;
  url?: string;
  score?: number;
}

function citationUrl(source: Citation) {
  if (source.url && /^https?:\/\//i.test(source.url)) return source.url;
  if (/^https?:\/\//i.test(source.reference)) return source.reference;
  return null;
}

function SiteIcon({ source }: { source: Citation }) {
  const url = citationUrl(source);
  let favicon: string | null = null;
  if (url) {
    try {
      favicon = `https://www.google.com/s2/favicons?domain=${encodeURIComponent(new URL(url).hostname)}&sz=64`;
    } catch {
      favicon = null;
    }
  }
  return favicon ? (
    // Remote favicon URLs are supplied by the citation's validated URL host.
    // eslint-disable-next-line @next/next/no-img-element
    <img src={favicon} alt="" className="h-4 w-4 shrink-0 rounded-sm" />
  ) : (
    <Globe2 className="h-4 w-4 shrink-0 text-muted-foreground" />
  );
}

export function SourceList({
  sources,
  emptyText,
}: {
  sources: Citation[];
  emptyText?: string;
}) {
  if (!sources.length)
    return (
      <EmptyState
        icon={<SearchX className="h-5 w-5" />}
        title="No relevant evidence retrieved"
        description={
          emptyText ??
          "No indexed documents matched this request. Any draft should be treated as unsupported and reviewed carefully."
        }
      />
    );
  return (
    <ul className="space-y-3">
      {sources.map((source, index) => {
        const url = citationUrl(source);
        return (
          <li
            key={`${source.document}-${index}`}
            className="overflow-hidden rounded-xl border bg-surface/50 p-3"
          >
            <div className="flex min-w-0 items-center gap-2">
              <span className="grid h-5 w-5 shrink-0 place-items-center rounded bg-info-soft text-[10px] font-semibold text-primary">
                {index + 1}
              </span>
              <SiteIcon source={source} />
              <p
                className="min-w-0 flex-1 truncate text-sm font-medium"
                title={source.document}
              >
                {source.document}
              </p>
            </div>
            {source.excerpt && (
              <p className="mt-2 break-words border-l-2 border-primary/40 pl-3 text-sm text-muted-foreground">
                “{source.excerpt}”
              </p>
            )}
            {url ? (
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 flex items-start gap-1 break-all text-[11px] text-primary hover:underline"
              >
                <span className="min-w-0">{url}</span>
                <ExternalLink className="mt-0.5 h-3 w-3 shrink-0" />
              </a>
            ) : (
              <p className="mt-2 break-all text-[11px] text-muted-foreground">
                {source.reference}
              </p>
            )}
            {source.score !== undefined && (
              <p className="mt-1 text-[10px] text-muted-foreground">
                Relevance {source.score.toFixed(2)}
              </p>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function CitationChips({
  sources,
  onSelect,
}: {
  sources: Citation[];
  onSelect?: (i: number) => void;
}) {
  const handleSelectCitation = (index: number) => () => onSelect?.(index);
  const handleViewAllCitations = () => onSelect?.(-1);
  if (!sources.length) return null;
  return (
    <div className="flex max-w-full items-center gap-1.5 overflow-x-auto pb-1">
      {sources.map((source, index) => (
        <button
          key={`${source.document}-${index}`}
          type="button"
          onClick={handleSelectCitation(index)}
          title={source.document}
          className="inline-flex max-w-[190px] shrink-0 items-center gap-2 rounded-full border bg-background px-2.5 py-1.5 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:bg-info-soft hover:text-foreground"
        >
          <SiteIcon source={source} />
          <span className="max-w-[130px] truncate">{source.document}</span>
        </button>
      ))}
      <button
        type="button"
        onClick={handleViewAllCitations}
        aria-label="View all citations"
        title="View all citations"
        className="grid h-7 w-7 shrink-0 place-items-center rounded-full border bg-background text-muted-foreground hover:bg-muted hover:text-foreground"
      >
        <ChevronDown className="h-4 w-4" />
      </button>
    </div>
  );
}
