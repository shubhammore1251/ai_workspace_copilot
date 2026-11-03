"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Bot,
  BookOpen,
  Check,
  ChevronUp,
  FileSearch,
  Loader2,
  MessageSquarePlus,
  SendHorizontal,
  ShieldCheck,
  TriangleAlert,
  X,
  Pencil,
  Trash2,
} from "lucide-react";
import {
  CitationChips,
  SourceList,
  type Citation,
} from "@/components/SourceCitations";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  chatApi,
  type ChatCitation,
  type ChatConversation,
  type ChatExecutionStatus,
  type ChatMessage,
} from "@/lib/api/services/chat";
import {
  pendingActionsApi,
  type PendingAction,
} from "@/lib/api/services/pending-actions";
import { currentUser } from "@/lib/mock-data";
import { cn } from "@/lib/utils";

type UiMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  sources: Citation[];
  error?: boolean;
};
type Phase =
  | "queued"
  | "planning"
  | "retrieving"
  | "generating"
  | "finalizing"
  | null;
const PAGE_SIZE = 30;
const CONVERSATION_PAGE_SIZE = 30;
const suggestions = [
  "What is our refund policy?",
  "Summarize the key points in my uploaded documents.",
  "What are the escalation criteria for customer issues?",
];

function toCitation(source: ChatCitation): Citation {
  return {
    document:
      source.filename || source.title || source.source || "Knowledge source",
    excerpt: source.citation || source.location || "Retrieved source",
    reference: source.location || source.url || "Workspace knowledge",
    ...(typeof source.score === "number" ? { score: source.score } : {}),
  };
}
function mapMessage(
  message: ChatMessage,
  citations: Citation[] = [],
): UiMessage {
  return {
    id: message.id,
    role: message.role === "user" ? "user" : "assistant",
    text: message.content,
    sources: citations,
  };
}
function errorText(error: unknown) {
  return error instanceof Error && error.message
    ? error.message
    : "Something went wrong while contacting the assistant. Please try again.";
}
function renderMessageContent(content: string) {
  const pattern = /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>]+)/g;
  const parts = content.split(pattern);

  return parts.map((part, index) => {
    if (!part) return null;

    const markdownLink = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (markdownLink) {
      return (
        <a
          key={index}
          href={markdownLink[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium text-primary underline decoration-primary/50 underline-offset-2 break-all hover:decoration-primary"
        >
          {markdownLink[1]}
        </a>
      );
    }

    if (/^https?:\/\//i.test(part)) {
      const trailing = part.match(/[.,!?;:]+$/)?.[0] ?? "";
      const url = trailing ? part.slice(0, -trailing.length) : part;
      return (
        <span key={index}>
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-primary underline decoration-primary/50 underline-offset-2 break-all hover:decoration-primary"
          >
            {url}
          </a>
          {trailing}
        </span>
      );
    }

    return <span key={index}>{part}</span>;
  });
}

function formatJson(value: Record<string, unknown>) {
  const entries = Object.entries(value || {});
  if (!entries.length) return "No additional arguments";
  return entries
    .map(
      ([key, item]) =>
        `${key}: ${typeof item === "string" ? item : JSON.stringify(item)}`,
    )
    .join("\n");
}

function buildConversationTitle(question: string, answer: string) {
  const clean = (value: string) =>
    value
      .replace(/```[\s\S]*?```/g, " ")
      .replace(/https?:\/\/\S+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  const q = clean(question).replace(/[?!.]+$/, "");
  const a = clean(answer).split(/[.!?]/)[0] || "";
  const questionWords = q.split(" ").filter(Boolean).slice(0, 7);
  const answerWords = a.split(" ").filter(Boolean).slice(0, 5);
  const combined = [...questionWords, ...answerWords].join(" ");
  return combined.length > 58
    ? `${combined.slice(0, 55).trimEnd()}…`
    : combined || "New chat";
}

export default function ChatPage() {
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [conversationOffset, setConversationOffset] = useState(0);
  const [hasMoreConversations, setHasMoreConversations] = useState(true);
  const [loadingConversations, setLoadingConversations] = useState(false);
  const [typingTitleId, setTypingTitleId] = useState<string | null>(null);
  const [editingConversationId, setEditingConversationId] = useState<
    string | null
  >(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [conversationActionBusy, setConversationActionBusy] = useState<
    string | null
  >(null);
  const [conversationPendingDelete, setConversationPendingDelete] =
    useState<ChatConversation | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [input, setInput] = useState("");
  const [phase, setPhase] = useState<Phase>(null);
  const [phaseIndex, setPhaseIndex] = useState(0);
  const [activeSources, setActiveSources] = useState<Citation[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [hasOlderMessages, setHasOlderMessages] = useState(false);
  const [nextMessageCursor, setNextMessageCursor] = useState<string | null>(
    null,
  );
  const [pendingActions, setPendingActions] = useState<PendingAction[]>([]);
  const [actionBusy, setActionBusy] = useState<string | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const busyRef = useRef(false);
  const pollRef = useRef(false);

  const refreshConversations = useCallback(
    async (reset = true) => {
      setLoadingConversations(true);
      try {
        const offset = reset ? 0 : conversationOffset;
        const response = await chatApi.listConversations({
          limit: CONVERSATION_PAGE_SIZE,
          offset,
        });
        const items = response.items ?? [];
        setConversations((current) =>
          reset
            ? items
            : [
                ...current,
                ...items.filter(
                  (item) => !current.some((old) => old.id === item.id),
                ),
              ],
        );
        setConversationOffset(offset + items.length);
        setHasMoreConversations(offset + items.length < response.total);
        return items;
      } finally {
        setLoadingConversations(false);
      }
    },
    [conversationOffset],
  );

  const loadActions = useCallback(async (id: string) => {
    try {
      const actions = await pendingActionsApi.list({
        status: "all",
        limit: 100,
      });
      setPendingActions(
        actions.filter((action) => action.conversation_id === id),
      );
    } catch {
      setPendingActions([]);
    }
  }, []);

  const resumeExecutions = useCallback(
    async (id: string, executions: ChatExecutionStatus[]) => {
      if (pollRef.current) return;
      const active = executions.filter(
        (item) => item.status === "queued" || item.status === "running",
      );
      if (!active.length) return;
      pollRef.current = true;
      setPhase("queued");
      try {
        for (const execution of active) {
          for (let attempt = 0; attempt < 120; attempt += 1) {
            await new Promise((resolve) => window.setTimeout(resolve, 1500));
            const status = await chatApi.getExecution(
              id,
              execution.execution_id,
            );
            if (
              status.status === "completed" ||
              status.status === "failed" ||
              status.status === "cancelled"
            ) {
              const [history] = await Promise.all([
                chatApi.getInitialHistory(id, PAGE_SIZE),
                loadActions(id),
              ]);
              const rows = [...(history.data ?? [])].sort(
                (a, b) =>
                  new Date(a.created_at).getTime() -
                  new Date(b.created_at).getTime(),
              );
              setMessages(
                rows.map((message) =>
                  mapMessage(
                    message,
                    status.assistant_message?.id === message.id
                      ? (status.citations ?? []).map(toCitation)
                      : [],
                  ),
                ),
              );
              if (status.status !== "completed")
                setPageError(
                  status.error ||
                    "The assistant could not complete this request.",
                );
              break;
            }
            setPhase(status.status === "queued" ? "queued" : "retrieving");
          }
        }
      } catch (error) {
        setPageError(errorText(error));
      } finally {
        pollRef.current = false;
        setPhase(null);
      }
    },
    [loadActions],
  );

  const loadConversation = useCallback(
    async (id: string) => {
      setLoadingHistory(true);
      setPageError(null);
      setMessages([]);
      setPendingActions([]);
      try {
        const [detail, history, executionResponse] = await Promise.all([
          chatApi.getConversation(id),
          chatApi.getInitialHistory(id, PAGE_SIZE),
          chatApi.listExecutions(id, 100),
          loadActions(id),
        ]);
        const citationByMessage = new Map<string, Citation[]>();
        for (const execution of executionResponse.items ?? [])
          if (execution.assistant_message?.id)
            citationByMessage.set(
              execution.assistant_message.id,
              (execution.citations ?? []).map(toCitation),
            );
        const rows = history.data?.length
          ? history.data
          : (detail.messages ?? []);
        const ordered = [...rows].sort(
          (a, b) =>
            new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
        );
        const mapped = ordered.map((message) =>
          mapMessage(message, citationByMessage.get(message.id) ?? []),
        );
        setConversationId(id);
        setMessages(mapped);
        setActiveSources(
          [...mapped].reverse().find((item) => item.sources.length)?.sources ??
            [],
        );
        setHasOlderMessages(Boolean(history.pagination?.has_more));
        setNextMessageCursor(history.pagination?.next_cursor ?? null);
        void resumeExecutions(id, executionResponse.items ?? []);
      } catch (error) {
        setPageError(errorText(error));
      } finally {
        setLoadingHistory(false);
      }
    },
    [loadActions, resumeExecutions],
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const items = await refreshConversations(true);
        if (!cancelled && items?.length) await loadConversation(items[0].id);
      } catch (error) {
        if (!cancelled) setPageError(errorText(error));
      } finally {
        if (!cancelled) setLoadingHistory(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []); // initial load only

  useEffect(() => {
    if (phase) {
      const timer = window.setInterval(
        () => setPhaseIndex((value) => (value + 1) % 4),
        2600,
      );
      return () => window.clearInterval(timer);
    }
    setPhaseIndex(0);
  }, [phase]);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, phase]);

  const loadOlderMessages = async () => {
    if (!conversationId || !nextMessageCursor || loadingOlder) return;
    setLoadingOlder(true);
    try {
      const page = await chatApi.getOlderMessages(
        conversationId,
        nextMessageCursor,
        PAGE_SIZE,
      );
      const older = [...(page.data ?? [])].sort(
        (a, b) =>
          new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
      );
      setMessages((current) => [
        ...older.map((message) => mapMessage(message)),
        ...current,
      ]);
      setHasOlderMessages(Boolean(page.pagination?.has_more));
      setNextMessageCursor(page.pagination?.next_cursor ?? null);
    } catch (error) {
      setPageError(errorText(error));
    } finally {
      setLoadingOlder(false);
    }
  };

  const startNewConversation = () => {
    if (busyRef.current) return;
    setConversationId(null);
    setMessages([]);
    setPendingActions([]);
    setActiveSources([]);
    setInput("");
    setPageError(null);
    setPhase(null);
    setHasOlderMessages(false);
    setNextMessageCursor(null);
    inputRef.current?.focus();
  };

  const beginRenameConversation = (conversation: ChatConversation) => {
    setEditingConversationId(conversation.id);
    setEditingTitle(conversation.title || "New chat");
  };

  const cancelRenameConversation = () => {
    setEditingConversationId(null);
    setEditingTitle("");
  };

  const saveConversationTitle = async (id: string) => {
    const title = editingTitle.trim();
    if (!title || conversationActionBusy) return;
    const previous =
      conversations.find((item) => item.id === id)?.title ?? "New chat";
    setConversationActionBusy(id);
    setConversations((current) =>
      current.map((item) => (item.id === id ? { ...item, title } : item)),
    );
    try {
      await chatApi.updateConversationTitle(id, title);
      cancelRenameConversation();
    } catch (error) {
      setConversations((current) =>
        current.map((item) =>
          item.id === id ? { ...item, title: previous } : item,
        ),
      );
      setPageError(errorText(error));
    } finally {
      setConversationActionBusy(null);
    }
  };

  const deleteConversation = async () => {
    const conversation = conversationPendingDelete;
    if (!conversation || conversationActionBusy) return;
    setConversationActionBusy(conversation.id);
    try {
      await chatApi.deleteConversation(conversation.id);
      setConversationPendingDelete(null);
      const remaining = conversations.filter(
        (item) => item.id !== conversation.id,
      );
      setConversations(remaining);
      if (editingConversationId === conversation.id) cancelRenameConversation();
      if (conversationId === conversation.id) {
        if (remaining.length) {
          await loadConversation(remaining[0].id);
        } else {
          startNewConversation();
          setLoadingHistory(false);
        }
      }
      setPageError(null);
    } catch (error) {
      setPageError(errorText(error));
    } finally {
      setConversationActionBusy(null);
    }
  };

  const waitForExecution = async (id: string, executionId: string) => {
    for (let attempt = 0; attempt < 120; attempt += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, 1500));
      const status: ChatExecutionStatus = await chatApi.getExecution(
        id,
        executionId,
      );
      if (status.status === "completed") {
        if (!status.assistant_message)
          throw new Error(
            "The assistant finished without returning a message.",
          );
        return {
          message: status.assistant_message,
          citations: (status.citations ?? []).map(toCitation),
        };
      }
      if (status.status === "failed" || status.status === "cancelled")
        throw new Error(
          status.error || "The assistant could not complete this request.",
        );
      setPhase(status.status === "queued" ? "queued" : "retrieving");
    }
    throw new Error(
      "The assistant is taking longer than expected. Check this conversation again shortly.",
    );
  };

  const ask = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || busyRef.current) return;
    busyRef.current = true;
    setPageError(null);
    setInput("");
    setMessages((current) => [
      ...current,
      { id: `local-${Date.now()}`, role: "user", text, sources: [] },
    ]);
    setPhase("planning");
    try {
      let id = conversationId;
      if (!id) {
        const created = await chatApi.createConversation({ title: "New chat" });
        id = created.id;
        setConversationId(id);
        setConversations((current) => [
          { ...created, title: "New chat" },
          ...current.filter((item) => item.id !== created.id),
        ]);
      }
      const accepted = await chatApi.sendMessage(id, text);
      setMessages((current) => [
        ...current.filter(
          (item) => !item.id.startsWith("local-") || item.text !== text,
        ),
        mapMessage(accepted.user_message),
      ]);
      setPhase("retrieving");
      const result = await waitForExecution(id, accepted.execution_id);
      setPhase("finalizing");
      setMessages((current) => [
        ...current,
        mapMessage(result.message, result.citations),
      ]);
      setActiveSources(result.citations);
      const generatedTitle = buildConversationTitle(
        text,
        result.message.content,
      );
      setTypingTitleId(id);
      setConversations((current) =>
        current.map((item) => (item.id === id ? { ...item, title: "" } : item)),
      );
      for (let index = 1; index <= generatedTitle.length; index += 1) {
        const partialTitle = generatedTitle.slice(0, index);
        setConversations((current) =>
          current.map((item) =>
            item.id === id ? { ...item, title: partialTitle } : item,
          ),
        );
        await new Promise((resolve) => window.setTimeout(resolve, 28));
      }
      await chatApi.updateConversationTitle(id, generatedTitle);
      setTypingTitleId(null);
      await loadActions(id);
      void refreshConversations(true);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: `error-${Date.now()}`,
          role: "assistant",
          text: errorText(error),
          sources: [],
          error: true,
        },
      ]);
    } finally {
      setPhase(null);
      busyRef.current = false;
      inputRef.current?.focus();
    }
  };

  const decideAction = async (
    action: PendingAction,
    decision: "approve" | "deny",
  ) => {
    if (actionBusy) return;

    setActionBusy(action.id);

    try {
      const response =
        decision === "approve"
          ? await pendingActionsApi.approve(action.id)
          : await pendingActionsApi.deny(action.id);

      setPendingActions((current) =>
        current.map((item) => (item.id === action.id ? response.action : item)),
      );

      const assistantMessage = response.assistant_message;

      if (assistantMessage != null) {
        const mappedMessage = mapMessage(assistantMessage);

        setMessages((current) =>
          current.some((item) => item.id === mappedMessage.id)
            ? current
            : [...current, mappedMessage],
        );
      }

      setPageError(null);
    } catch (error) {
      setPageError(errorText(error));
      await loadActions(action.conversation_id || conversationId || "");
    } finally {
      setActionBusy(null);
    }
  };

  const phaseLabels = [
    "Planning the request",
    "Searching your workspace knowledge",
    "Preparing an evidence-based response",
    "Finalizing the answer",
  ];
  const phaseIcons = [FileSearch, FileSearch, Loader2, ShieldCheck];
  const PhaseIcon = phaseIcons[phaseIndex];

  return (
    <div className="grid h-[calc(100vh-8rem)] min-h-[560px] grid-cols-1 gap-4 lg:grid-cols-[250px_minmax(0,1fr)_300px]">
      <aside className="hidden min-h-0 flex-col rounded-2xl border bg-card p-3 shadow-card lg:flex">
        <Button
          variant="outline"
          size="sm"
          className="justify-start"
          onClick={startNewConversation}
          disabled={!!phase}
        >
          <MessageSquarePlus className="mr-2 h-4 w-4" />
          New conversation
        </Button>
        <div className="mt-4 flex items-center justify-between border-b px-2 pb-2">
          <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
            History
          </p>
          <span className="text-[10px] text-muted-foreground">
            {conversations.length || ""}
          </span>
        </div>
        <ul className="mt-1 min-h-0 flex-1 divide-y divide-border/60 overflow-y-auto text-sm">
          {conversations.map((item) => (
            <li
              key={item.id}
              className={cn(
                "group flex min-w-0 items-center gap-1 rounded-md px-1 py-1",
                item.id === conversationId && "bg-info-soft/70",
              )}
            >
              {editingConversationId === item.id ? (
                <div className="flex min-w-0 flex-1 items-center gap-1 px-1 py-1">
                  <input
                    autoFocus
                    value={editingTitle}
                    maxLength={120}
                    onChange={(event) => setEditingTitle(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        void saveConversationTitle(item.id);
                      }
                      if (event.key === "Escape") cancelRenameConversation();
                    }}
                    aria-label="Conversation title"
                    className="h-8 min-w-0 flex-1 rounded-md border bg-background px-2 text-xs outline-none focus:border-primary"
                  />
                  <button
                    type="button"
                    title="Save title"
                    aria-label="Save title"
                    disabled={
                      !editingTitle.trim() || conversationActionBusy === item.id
                    }
                    onClick={() => void saveConversationTitle(item.id)}
                    className="rounded p-1.5 text-primary hover:bg-background disabled:opacity-40"
                  >
                    <Check className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    title="Cancel rename"
                    aria-label="Cancel rename"
                    onClick={cancelRenameConversation}
                    className="rounded p-1.5 text-muted-foreground hover:bg-background"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => void loadConversation(item.id)}
                    disabled={
                      !!phase || loadingHistory || !!conversationActionBusy
                    }
                    className={cn(
                      "min-w-0 flex-1 truncate rounded-md px-2 py-2 text-left text-xs hover:bg-muted disabled:opacity-50",
                      item.id === conversationId && "font-medium text-primary",
                    )}
                  >
                    {typingTitleId === item.id ? (
                      <span className="inline-block animate-pulse">
                        {item.title || "New chat"}
                        <span className="ml-0.5 animate-pulse">▍</span>
                      </span>
                    ) : (
                      item.title || "New chat"
                    )}
                  </button>
                  <div className="flex shrink-0 items-center opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                    <button
                      type="button"
                      title="Edit conversation title"
                      aria-label={`Edit ${item.title || "conversation"} title`}
                      disabled={!!conversationActionBusy}
                      onClick={() => beginRenameConversation(item)}
                      className="rounded p-1.5 text-muted-foreground hover:bg-background hover:text-foreground disabled:opacity-40"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Delete conversation"
                      aria-label={`Delete ${item.title || "conversation"}`}
                      disabled={!!conversationActionBusy}
                      onClick={() => setConversationPendingDelete(item)}
                      className="rounded p-1.5 text-muted-foreground hover:bg-danger-soft hover:text-danger disabled:opacity-40"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </>
              )}
            </li>
          ))}
          {loadingConversations &&
            Array.from({ length: 3 }).map((_, i) => (
              <li key={i} className="px-1 py-2">
                <Skeleton className="h-8 w-full" />
              </li>
            ))}
          {!conversations.length && !loadingConversations && (
            <li className="px-2 py-3 text-xs text-muted-foreground">
              No conversations yet.
            </li>
          )}
        </ul>
        {hasMoreConversations && (
          <Button
            variant="ghost"
            size="sm"
            className="mt-2"
            disabled={loadingConversations}
            onClick={() => void refreshConversations(false)}
          >
            {loadingConversations ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <ChevronUp className="mr-2 h-4 w-4 rotate-180" />
            )}
            Load older chats
          </Button>
        )}
        <div className="mt-3 border-t pt-3">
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
        </div>
      </aside>

      <section className="flex min-h-0 flex-col rounded-2xl border bg-card shadow-card">
        <header className="flex items-center justify-between border-b px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-ai text-primary-foreground">
              <Bot className="h-4 w-4" />
            </span>
            <div>
              <h1 className="text-sm font-semibold">Knowledge Assistant</h1>
              <p className="text-xs text-muted-foreground">
                Answers grounded in your indexed workspace knowledge
              </p>
            </div>
          </div>
          {loadingHistory && (
            <span className="text-xs text-muted-foreground">
              Loading conversation…
            </span>
          )}
        </header>
        <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-5 py-5">
          {pageError && (
            <div
              role="alert"
              className="rounded-lg border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger"
            >
              {pageError}
            </div>
          )}
          {loadingHistory && !messages.length && (
            <div className="space-y-5">
              {[0, 1, 2].map((i) => (
                <div key={i} className="flex gap-3">
                  <Skeleton className="h-8 w-8 rounded-lg" />
                  <div className="flex-1 space-y-2">
                    <Skeleton className="h-4 w-3/4" />
                    <Skeleton className="h-4 w-1/2" />
                  </div>
                </div>
              ))}
            </div>
          )}
          {hasOlderMessages && !loadingHistory && (
            <div className="flex justify-center">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => void loadOlderMessages()}
                disabled={loadingOlder}
              >
                {loadingOlder ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <ChevronUp className="mr-2 h-4 w-4" />
                )}
                Load older messages
              </Button>
            </div>
          )}
          {!messages.length && !loadingHistory && (
            <div className="mx-auto flex max-w-md flex-col items-center pt-8 text-center">
              <span className="grid h-12 w-12 place-items-center rounded-2xl bg-ai-soft text-ai">
                <FileSearch className="h-6 w-6" />
              </span>
              <h2 className="mt-3 text-lg font-semibold">
                Ask about your company knowledge
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Answers use indexed documents and show the evidence retrieved
                for each response.
              </p>
              <div className="mt-5 flex w-full flex-col gap-2">
                {suggestions.map((suggestion) => (
                  <button
                    type="button"
                    key={suggestion}
                    onClick={() => void ask(suggestion)}
                    disabled={!!phase}
                    className="rounded-xl border px-4 py-2.5 text-left text-sm hover:border-primary hover:bg-info-soft disabled:opacity-50"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((message) => (
            <div
              key={message.id}
              className={cn(
                "flex gap-3",
                message.role === "user" && "justify-end",
              )}
            >
              {message.role === "assistant" && (
                <span
                  aria-label="AI assistant"
                  title="AI assistant"
                  className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary text-primary-foreground shadow-sm"
                >
                  <Bot className="h-5 w-5" />
                </span>
              )}
              <div
                className={cn(
                  "max-w-[88%] min-w-0",
                  message.role === "assistant" &&
                    "rounded-2xl rounded-tl-md border border-border bg-card px-4 py-3.5 shadow-sm",
                  message.role === "user" &&
                    "rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-primary-foreground shadow-sm",
                )}
              >
                {message.role === "assistant" && (
                  <p className="mb-1.5 text-[11px] font-semibold tracking-wide text-primary">
                    Workspace Assistant
                  </p>
                )}
                {message.error ? (
                  <div
                    role="alert"
                    className="flex items-center gap-2 rounded-xl bg-danger-soft px-3 py-2 text-sm text-danger"
                  >
                    <TriangleAlert className="h-4 w-4 shrink-0" />
                    {message.text}
                  </div>
                ) : (
                  <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">
                    {renderMessageContent(message.text)}
                  </p>
                )}
                {message.role === "assistant" &&
                  !message.error &&
                  message.sources.length > 0 && (
                    <div className="mt-3">
                      <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                        Sources
                      </p>
                      <CitationChips
                        sources={message.sources}
                        onSelect={() => setActiveSources(message.sources)}
                      />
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

          {pendingActions
            .filter((action) => action.status === "pending_approval")
            .map((action) => (
              <div
                key={action.id}
                className="ml-10 max-w-xl rounded-xl border border-warning/40 bg-warning-soft/30 p-4"
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <ShieldCheck className="h-4 w-4 text-warning" />
                  Approval required
                </div>
                <p className="mt-2 text-sm">{action.summary}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-muted-foreground">
                  <span>
                    Provider:{" "}
                    <strong className="text-foreground">
                      {action.provider}
                    </strong>
                  </span>
                  <span>
                    Tool:{" "}
                    <strong className="text-foreground">
                      {action.tool_name}
                    </strong>
                  </span>
                  <span>
                    Operation:{" "}
                    <strong className="text-foreground">
                      {action.operation_type}
                    </strong>
                  </span>
                  <span>
                    Expires:{" "}
                    <strong className="text-foreground">
                      {new Date(action.expires_at).toLocaleString()}
                    </strong>
                  </span>
                </div>
                <pre className="mt-3 max-h-36 overflow-auto rounded-lg bg-background p-3 text-xs whitespace-pre-wrap">
                  {formatJson(action.arguments)}
                </pre>
                <div className="mt-3 flex gap-2">
                  <Button
                    size="sm"
                    disabled={!!actionBusy}
                    onClick={() => void decideAction(action, "approve")}
                  >
                    {actionBusy === action.id ? (
                      <Loader2 className="mr-1 h-4 w-4 animate-spin" />
                    ) : (
                      <Check className="mr-1 h-4 w-4" />
                    )}
                    Approve & execute
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!!actionBusy}
                    onClick={() => void decideAction(action, "deny")}
                  >
                    <X className="mr-1 h-4 w-4" />
                    Deny
                  </Button>
                </div>
              </div>
            ))}
          {pendingActions
            .filter((action) =>
              ["executed", "denied", "failed", "expired"].includes(
                action.status,
              ),
            )
            .slice(-3)
            .map((action) => (
              <div
                key={action.id}
                className="ml-10 max-w-xl rounded-lg border bg-muted/40 px-3 py-2 text-xs text-muted-foreground"
              >
                Action {action.status}: {action.summary}
                {action.error_code ? ` (${action.error_code})` : ""}
              </div>
            ))}
          {phase && (
            <div className="flex items-start gap-3" aria-live="polite">
              <span
                aria-label="AI assistant processing"
                className="grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary text-primary-foreground shadow-sm"
              >
                <Bot className="h-5 w-5" />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-medium">
                  {phase === "queued"
                    ? "Waiting for an available agent…"
                    : phaseLabels[phaseIndex]}
                </p>
                <div className="mt-2 flex items-center gap-1.5">
                  {phaseLabels.map((label, index) => (
                    <span
                      key={label}
                      title={label}
                      className={cn(
                        "h-1.5 flex-1 rounded-full",
                        index <= phaseIndex ? "bg-primary" : "bg-muted",
                      )}
                    />
                  ))}
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  This may take a few moments. Your response will appear here
                  automatically.
                </p>
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void ask(input);
          }}
          className="border-t p-3"
        >
          <div className="flex items-end gap-2 rounded-xl border bg-background p-2 focus-within:border-primary">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  void ask(input);
                }
              }}
              rows={1}
              maxLength={10000}
              placeholder="Ask a question about your workspace knowledge…"
              aria-label="Message"
              className="max-h-32 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none"
              disabled={!!phase}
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
            Responses are generated by your connected agent workflow. Press
            Enter to send; Shift+Enter for a new line.
          </p>
        </form>
      </section>

      <aside className="hidden min-h-0 flex-col rounded-2xl border bg-card shadow-card lg:flex">
        <header className="border-b px-4 py-3.5">
          <h2 className="text-sm font-semibold">Cited sources</h2>
          <p className="text-xs text-muted-foreground">
            References cited in the selected answer
          </p>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          <SourceList
            sources={activeSources}
            emptyText="Select an answer with citations to inspect its supporting evidence."
          />
        </div>
      </aside>

      {conversationPendingDelete && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !conversationActionBusy)
              setConversationPendingDelete(null);
          }}
        >
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="delete-conversation-title"
            aria-describedby="delete-conversation-description"
            className="w-full max-w-md rounded-xl border bg-card p-5 shadow-2xl"
          >
            <div className="flex items-start gap-3">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-danger-soft text-danger">
                <Trash2 className="h-5 w-5" />
              </span>
              <div className="min-w-0 flex-1">
                <h2
                  id="delete-conversation-title"
                  className="text-base font-semibold"
                >
                  Delete conversation?
                </h2>
                <p
                  id="delete-conversation-description"
                  className="mt-1 text-sm text-muted-foreground"
                >
                  This will permanently delete{" "}
                  <strong className="break-words text-foreground">
                    {conversationPendingDelete.title || "New chat"}
                  </strong>{" "}
                  and all its messages. This action cannot be undone.
                </p>
              </div>
              <button
                type="button"
                aria-label="Close dialog"
                disabled={!!conversationActionBusy}
                onClick={() => setConversationPendingDelete(null)}
                className="rounded-md p-1 text-muted-foreground hover:bg-muted disabled:opacity-50"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={!!conversationActionBusy}
                onClick={() => setConversationPendingDelete(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                disabled={!!conversationActionBusy}
                onClick={() => void deleteConversation()}
              >
                {conversationActionBusy === conversationPendingDelete.id ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Deleting…
                  </>
                ) : (
                  <>
                    <Trash2 className="mr-2 h-4 w-4" />
                    Delete conversation
                  </>
                )}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
