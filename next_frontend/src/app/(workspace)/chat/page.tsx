
"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  FileSearch,
  MessageSquarePlus,
  Paperclip,
  SendHorizontal,
  TriangleAlert,
  X,
} from "lucide-react";

import { chatSeed, currentUser } from "@/lib/mock-data";
import {
  CitationChips,
  SourceList,
  type Citation,
} from "@/components/SourceCitations";
import { PrototypeNote } from "@/components/primitives";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type Msg = {
  role: "user" | "assistant";
  text: string;
  sources?: Citation[];
  error?: boolean;
};

const suggestions: [string, string, string] = [
  "What is our refund policy?",
  "Find troubleshooting steps for export failures.",
  "When should I escalate this issue?",
];

const canned: Record<string, Omit<Msg, "role">> = {
  [suggestions[0]]: {
    text: chatSeed.answer,
    sources: chatSeed.sources,
  },
  [suggestions[1]]: {
    text: 'For export timeouts, use the background export option (Reports → Export → "Email me the file"). Exports over 50,000 rows can exceed the browser time limit. If the workaround fails for a paid customer, escalate to engineering.',
    sources: [
      {
        document: "Export Troubleshooting Guide.pdf",
        excerpt:
          "Exports larger than 50,000 rows may time out in the browser. Use the background export option.",
        reference: "Section 2.1, page 4",
      },
      {
        document: "Escalation Policy.docx",
        excerpt:
          "Escalate to engineering when a documented workaround fails for a customer on a paid plan.",
        reference: "Section 3, page 2",
      },
    ],
  },
  [suggestions[2]]: {
    text: "Escalate when a documented workaround fails for a paid-plan customer, when data appears stale for more than six hours, or when a billing error affects multiple invoices.",
    sources: [
      {
        document: "Escalation Policy.docx",
        excerpt:
          "Escalate to engineering when a documented workaround fails for a customer on a paid plan.",
        reference: "Section 3, page 2",
      },
    ],
  },
};

const history = [
  "Refund policy overview",
  "Export failure steps",
  "SSO configuration",
];

export default function ChatPage() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [phase, setPhase] = useState<null | "retrieving" | "generating">(null);
  const [active, setActive] = useState<Citation[]>([]);
  const [convFiles, setConvFiles] = useState<File[]>([]);

  const endRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, phase]);

  const ask = (text: string) => {
    if (!text.trim() || phase) return;

    setMsgs((messages) => [...messages, { role: "user", text }]);
    setInput("");
    setPhase("retrieving");

    window.setTimeout(() => {
      setPhase("generating");
    }, 700);

    window.setTimeout(() => {
      const hit = canned[text];

      const reply: Msg = text.toLowerCase().includes("error")
        ? {
            role: "assistant",
            text: "Something went wrong while contacting the assistant.",
            error: true,
          }
        : hit
          ? { role: "assistant", ...hit }
          : {
              role: "assistant",
              text: "I couldn't find relevant passages in your knowledge base for this question, so I can't give a supported answer. Try rephrasing, or add documentation that covers this topic.",
              sources: [],
            };

      setMsgs((messages) => [...messages, reply]);
      setActive(reply.sources ?? []);
      setPhase(null);
    }, 1500);
  };

  const startNewConversation = () => {
    setMsgs([]);
    setActive([]);
    setConvFiles([]);
    setInput("");
    setPhase(null);
  };

  return (
    <div className="grid h-[calc(100vh-8rem)] min-h-[560px] grid-cols-1 gap-4 lg:grid-cols-[220px_minmax(0,1fr)_320px]">
      <aside className="hidden flex-col rounded-2xl border bg-card p-3 shadow-card lg:flex">
        <Button
          variant="outline"
          size="sm"
          className="justify-start"
          onClick={startNewConversation}
        >
          <MessageSquarePlus />
          New conversation
        </Button>

        <p className="mt-4 px-2 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
          History
        </p>

        <ul className="mt-1 space-y-0.5 text-sm">
          {history.map((item) => (
            <li key={item}>
              <button
                type="button"
                className="w-full truncate rounded-md px-2 py-1.5 text-left hover:bg-muted"
              >
                {item}
              </button>
            </li>
          ))}
        </ul>

        <div className="mt-auto space-y-2 border-t pt-3">
          <Link
            href="/knowledge"
            className="block rounded-lg bg-info-soft p-2.5 text-xs hover:bg-accent"
          >
            <span className="flex items-center gap-1.5 font-semibold text-primary">
              <BookOpen className="h-3.5 w-3.5" />
              Company Knowledge
            </span>
            <span className="mt-0.5 block text-muted-foreground">
              Shared across eligible conversations
            </span>
          </Link>

          <div className="rounded-lg border p-2.5 text-xs">
            <span className="flex items-center gap-1.5 font-semibold">
              <Paperclip className="h-3.5 w-3.5" />
              Conversation Files · {convFiles.length}
            </span>
            <span className="mt-0.5 block text-muted-foreground">
              Only used in this conversation
            </span>
          </div>
        </div>
      </aside>

      <section className="flex min-h-0 flex-col rounded-2xl border bg-card shadow-card">
        <header className="flex items-center justify-between border-b px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-ai text-primary-foreground">
              <BookOpen className="h-4 w-4" />
            </span>
            <div>
              <h1 className="text-sm font-semibold">Knowledge Assistant</h1>
              <p className="text-xs text-muted-foreground">
                Answers from your indexed workspace knowledge
              </p>
            </div>
          </div>
        </header>

        <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-5 py-5">
          {msgs.length === 0 && (
            <div className="mx-auto flex max-w-md flex-col items-center pt-8 text-center">
              <span className="grid h-12 w-12 place-items-center rounded-2xl bg-ai-soft text-ai">
                <FileSearch className="h-6 w-6" />
              </span>

              <h2 className="mt-3 text-lg font-semibold">
                Ask about your company knowledge
              </h2>

              <p className="mt-1 text-sm text-muted-foreground">
                Answers use the same indexed documents as ticket resolution,
                with sources shown for each answer.
              </p>

              <div className="mt-5 flex w-full flex-col gap-2">
                {suggestions.map((suggestion) => (
                  <button
                    type="button"
                    key={suggestion}
                    onClick={() => ask(suggestion)}
                    disabled={!!phase}
                    className="rounded-xl border px-4 py-2.5 text-left text-sm hover:border-primary hover:bg-info-soft disabled:opacity-50"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          )}

          {msgs.map((message, index) => (
            <div
              key={`${index}-${message.role}`}
              className={cn(
                "flex gap-3",
                message.role === "user" && "justify-end",
              )}
            >
              {message.role === "assistant" && (
                <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-gradient-ai text-primary-foreground">
                  <BookOpen className="h-3.5 w-3.5" />
                </span>
              )}

              <div
                className={cn(
                  "max-w-[85%]",
                  message.role === "user" &&
                    "rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-primary-foreground",
                )}
              >
                {message.error ? (
                  <div
                    role="alert"
                    className="flex items-center gap-2 rounded-xl bg-danger-soft px-3 py-2 text-sm text-danger"
                  >
                    <TriangleAlert className="h-4 w-4 shrink-0" />
                    {message.text}
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        const previousMessage = msgs[index - 1];
                        if (previousMessage?.role === "user") {
                          ask(previousMessage.text);
                        }
                      }}
                    >
                      Retry
                    </Button>
                  </div>
                ) : (
                  <p className="whitespace-pre-line text-sm leading-relaxed">
                    {message.text}
                  </p>
                )}

                {message.role === "assistant" && message.sources && (
                  <div className="mt-3">
                    {message.sources.length > 0 ? (
                      <>
                        <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                          Sources
                        </p>
                        <CitationChips
                          sources={message.sources}
                          onSelect={() => setActive(message.sources ?? [])}
                        />
                      </>
                    ) : (
                      <p className="inline-flex items-center gap-1.5 rounded-md bg-warning-soft px-2 py-1 text-xs text-warning">
                        <TriangleAlert className="h-3 w-3" />
                        No relevant sources retrieved — answer not supported
                        by documentation
                      </p>
                    )}
                  </div>
                )}
              </div>

              {message.role === "user" && (
                <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-surface text-[10px] font-semibold text-primary">
                  {currentUser.initials}
                </span>
              )}
            </div>
          ))}

          {phase && (
            <div
              className="flex items-center gap-3 text-sm text-muted-foreground"
              aria-live="polite"
            >
              <span className="grid h-7 w-7 place-items-center rounded-lg bg-ai-soft text-ai">
                <FileSearch className="h-3.5 w-3.5 animate-pulse" />
              </span>
              {phase === "retrieving"
                ? "Searching knowledge base…"
                : "Composing answer from retrieved passages…"}
            </div>
          )}

          <div ref={endRef} />
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            ask(input);
          }}
          className="border-t p-3"
        >
          {convFiles.length > 0 && (
            <div className="mb-2">
              <p className="mb-1 px-1 text-[11px] text-muted-foreground">
                Conversation files — available to this conversation only, not
                added to Company Knowledge
              </p>

              <ul className="flex flex-wrap gap-1.5">
                {convFiles.map((file, index) => (
                  <li
                    key={`${file.name}-${index}`}
                    className="inline-flex items-center gap-1 rounded-md border bg-background py-0.5 pl-2 pr-0.5 text-xs"
                  >
                    <Paperclip className="h-3 w-3" />
                    <span className="max-w-[160px] truncate">
                      {file.name}
                    </span>
                    <button
                      type="button"
                      aria-label={`Remove ${file.name}`}
                      onClick={() =>
                        setConvFiles((files) =>
                          files.filter((_, fileIndex) => fileIndex !== index),
                        )
                      }
                      className="rounded p-0.5 hover:bg-muted"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex items-end gap-2 rounded-xl border bg-background p-2 focus-within:border-primary">
            <Button
              type="button"
              size="icon"
              variant="ghost"
              aria-label="Attach files to this conversation"
              onClick={() => fileRef.current?.click()}
            >
              <Paperclip />
            </Button>

            <input
              ref={fileRef}
              type="file"
              multiple
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(event) => {
                const files = event.target.files;
                if (files) {
                  setConvFiles((current) => [
                    ...current,
                    ...Array.from(files),
                  ]);
                }
                event.target.value = "";
              }}
            />

            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  ask(input);
                }
              }}
              rows={1}
              placeholder="Ask a question about your workspace knowledge…"
              aria-label="Message"
              className="max-h-32 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none"
            />

            <Button
              type="submit"
              size="icon"
              aria-label="Send"
              disabled={!input.trim() || !!phase}
            >
              <SendHorizontal />
            </Button>
          </div>

          <p className="mt-2 px-1 text-[11px] text-muted-foreground">
            Demo responses. Type "error" to preview the error state, or any
            other question to see the no-sources state.
          </p>
        </form>
      </section>

      <aside className="hidden min-h-0 flex-col rounded-2xl border bg-card shadow-card lg:flex">
        <header className="border-b px-4 py-3.5">
          <h2 className="text-sm font-semibold">Retrieved passages</h2>
          <p className="text-xs text-muted-foreground">
            Sources for the selected answer
          </p>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {msgs.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Sources appear here after you ask a question.
            </p>
          ) : (
            <SourceList
              sources={active}
              emptyText="No indexed passages matched the last question."
            />
          )}
        </div>

        <div className="p-3">
          <PrototypeNote>
            Responses are pre-written examples, not live model output.
          </PrototypeNote>
        </div>
      </aside>
    </div>
  );
}
