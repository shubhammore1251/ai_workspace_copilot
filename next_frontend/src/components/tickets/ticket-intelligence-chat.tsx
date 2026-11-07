"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import {
  Bot,
  Check,
  Clock3,
  Copy,
  Loader2,
  MessageSquarePlus,
  Pencil,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  ticketsApi,
  type TicketChatCitation,
  type TicketConversationMessage,
  type TicketConversationSummary,
} from "@/lib/api/services/tickets";

type Props = { ticketId: string };
type DisplayMessage = TicketConversationMessage & { localStatus?: "failed" };
type ConfirmationAction =
  | { type: "delete"; conversationId: string }
  | { type: "clear"; conversationId: string }
  | null;
type MessageContextMenu = { x: number; y: number; content: string } | null;

function citationTitle(citation: TicketChatCitation) {
  if (citation.url) return citation.title || "Open supporting source";
  return "Support knowledge";
}

function normalizeConversations(
  response:
    | TicketConversationSummary[]
    | { items: TicketConversationSummary[]; total: number },
): TicketConversationSummary[] {
  return Array.isArray(response) ? response : response.items || [];
}

export function TicketIntelligenceChat({ ticketId }: Props) {
  const [conversations, setConversations] = useState<
    TicketConversationSummary[]
  >([]);
  const [activeConversationId, setActiveConversationId] = useState<
    string | null
  >(null);
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [sending, setSending] = useState(false);
  const [editingConversationId, setEditingConversationId] = useState<
    string | null
  >(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [savingTitle, setSavingTitle] = useState(false);
  const [confirmation, setConfirmation] = useState<ConfirmationAction>(null);
  const [confirming, setConfirming] = useState(false);
  const [messageContextMenu, setMessageContextMenu] =
    useState<MessageContextMenu>(null);
  const messageScrollRef = useRef<HTMLDivElement>(null);
  const renameInputRef = useRef<HTMLInputElement>(null);

  const openConversation = useCallback(
    async (id: string) => {
      setLoadingHistory(true);
      setMessageContextMenu(null);
      try {
        const result = await ticketsApi.conversation(ticketId, id);
        setActiveConversationId(result.id);
        setMessages(Array.isArray(result.messages) ? result.messages : []);
      } catch (error) {
        toast.error(
          error instanceof Error
            ? error.message
            : "Unable to open conversation.",
        );
      } finally {
        setLoadingHistory(false);
      }
    },
    [ticketId],
  );

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const result = await ticketsApi.conversations(ticketId);
      const items = normalizeConversations(result);
      setConversations(items);
      if (items.length > 0) await openConversation(items[0].id);
      else {
        setActiveConversationId(null);
        setMessages([]);
      }
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to load conversations.",
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId, openConversation]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  useEffect(() => {
    const el = messageScrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, sending]);

  useEffect(() => {
    if (editingConversationId) renameInputRef.current?.focus();
  }, [editingConversationId]);

  useEffect(() => {
    if (!messageContextMenu) return;
    const close = () => setMessageContextMenu(null);
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    document.addEventListener("click", close);
    document.addEventListener("scroll", close, true);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("click", close);
      document.removeEventListener("scroll", close, true);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [messageContextMenu]);

  const newConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setDraft("");
    setEditingConversationId(null);
  };

  const beginRename = (conversation: TicketConversationSummary) => {
    setEditingConversationId(conversation.id);
    setEditingTitle(conversation.title || "Ticket investigation");
  };

  const cancelRename = () => {
    setEditingConversationId(null);
    setEditingTitle("");
  };

  const saveRename = async (conversationId: string) => {
    const title = editingTitle.trim();
    if (!title) {
      toast.error("Conversation title cannot be empty.");
      return;
    }
    setSavingTitle(true);
    try {
      await ticketsApi.renameConversation(ticketId, conversationId, title);
      setConversations((current) =>
        current.map((item) =>
          item.id === conversationId ? { ...item, title } : item,
        ),
      );
      cancelRename();
      toast.success("Conversation renamed.");
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to rename conversation.",
      );
    } finally {
      setSavingTitle(false);
    }
  };

  const handleRenameKeyDown = (
    event: KeyboardEvent<HTMLInputElement>,
    conversationId: string,
  ) => {
    if (event.key === "Enter") {
      event.preventDefault();
      void saveRename(conversationId);
    } else if (event.key === "Escape") {
      event.preventDefault();
      cancelRename();
    }
  };

  const runConfirmation = async () => {
    if (!confirmation) return;
    setConfirming(true);
    try {
      if (confirmation.type === "delete") {
        await ticketsApi.deleteConversation(
          ticketId,
          confirmation.conversationId,
        );
        if (activeConversationId === confirmation.conversationId) {
          setActiveConversationId(null);
          setMessages([]);
        }
        setConversations((current) =>
          current.filter((item) => item.id !== confirmation.conversationId),
        );
        toast.success("Conversation deleted.");
      } else {
        await ticketsApi.clearConversation(
          ticketId,
          confirmation.conversationId,
        );
        if (activeConversationId === confirmation.conversationId)
          setMessages([]);
        toast.success("Conversation messages cleared.");
      }
      setConfirmation(null);
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : "Unable to complete this action.",
      );
    } finally {
      setConfirming(false);
    }
  };

  const sendMessage = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const content = draft.trim();
    if (!content || sending) return;

    const optimisticId = `optimistic-${Date.now()}`;
    const timestamp = new Date().toISOString();
    setMessages((current) => [
      ...current,
      {
        id: optimisticId,
        role: "user",
        content,
        citations: [],
        created_at: timestamp,
      },
    ]);
    setDraft("");
    setSending(true);

    try {
      const queued = await ticketsApi.chat(
        ticketId,
        content,
        activeConversationId,
      );
      setActiveConversationId(queued.conversation_id);
      const history = await ticketsApi.conversations(ticketId);
      setConversations(normalizeConversations(history));
      let state: "queued" | "running" | "completed" | "failed" =
        queued.status as "queued" | "running" | "completed" | "failed";
      for (
        let attempt = 0;
        attempt < 180 && state !== "completed" && state !== "failed";
        attempt++
      ) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const status = await ticketsApi.chatExecution(
          ticketId,
          queued.execution_id,
        );
        state = status.status;
      }
      if (state !== "completed") {
        throw new Error(
          "Ticket assistant generation failed or timed out. Your message is saved; you can retry.",
        );
      }
      const conversation = await ticketsApi.conversation(
        ticketId,
        queued.conversation_id,
      );
      setMessages(conversation.messages || []);
      const updatedHistory = await ticketsApi.conversations(ticketId);
      setConversations(normalizeConversations(updatedHistory));
    } catch (error) {
      setMessages((current) =>
        current.map((message) =>
          message.id === optimisticId
            ? { ...message, localStatus: "failed" }
            : message,
        ),
      );
      setDraft(content);
      toast.error(
        error instanceof Error ? error.message : "Unable to send message.",
      );
    } finally {
      setSending(false);
    }
  };

  const copyMessage = async () => {
    if (!messageContextMenu) return;
    try {
      await navigator.clipboard.writeText(messageContextMenu.content);
      toast.success("Message copied.");
    } catch {
      toast.error("Unable to copy message. Check clipboard permissions.");
    } finally {
      setMessageContextMenu(null);
    }
  };

  return (
    <section className="grid h-[min(760px,calc(100dvh-250px))] min-h-[500px] min-w-0 grid-rows-[180px_minmax(0,1fr)] gap-3 overflow-hidden xl:grid-cols-[250px_minmax(0,1fr)] xl:grid-rows-1">
      <aside className="min-h-0 overflow-y-auto rounded-xl border bg-card p-3">
        <div className="flex items-center justify-between gap-2 px-1 py-1">
          <div>
            <h2 className="text-sm font-semibold">Conversations</h2>
            <p className="text-xs text-muted-foreground">
              For this ticket only
            </p>
          </div>
          <Button
            size="icon"
            variant="outline"
            aria-label="New conversation"
            onClick={newConversation}
          >
            <MessageSquarePlus className="h-4 w-4" />
          </Button>
        </div>
        <div className="mt-3 space-y-1">
          {loading ? (
            <p className="px-2 py-3 text-xs text-muted-foreground">
              Loading history…
            </p>
          ) : conversations.length === 0 ? (
            <p className="px-2 py-3 text-xs text-muted-foreground">
              No previous conversations.
            </p>
          ) : (
            conversations.map((conversation) => {
              const active = activeConversationId === conversation.id;
              const editing = editingConversationId === conversation.id;
              return (
                <div
                  key={conversation.id}
                  className={`group flex min-w-0 items-center gap-1 rounded-lg px-2 py-2 transition-colors hover:bg-muted ${active ? "bg-muted" : ""}`}
                >
                  {editing ? (
                    <input
                      ref={renameInputRef}
                      value={editingTitle}
                      onChange={(event) => setEditingTitle(event.target.value)}
                      onKeyDown={(event) =>
                        handleRenameKeyDown(event, conversation.id)
                      }
                      maxLength={160}
                      aria-label="Conversation title"
                      className="min-w-0 flex-1 rounded border bg-background px-2 py-2 text-sm outline-none focus:ring-2 focus:ring-ring"
                    />
                  ) : (
                    <button
                      type="button"
                      onClick={() => void openConversation(conversation.id)}
                      className="min-w-0 flex-1 rounded-md px-1 py-1 text-left"
                    >
                      <span className="block truncate text-sm font-medium">
                        {conversation.title || "Ticket investigation"}
                      </span>
                      <span className="mt-1 flex items-center gap-1 text-[11px] text-muted-foreground">
                        <Clock3 className="h-3 w-3" />
                        {new Date(conversation.updated_at).toLocaleDateString()}
                      </span>
                    </button>
                  )}
                  <div className="flex shrink-0 items-center gap-0.5">
                    {editing ? (
                      <>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7"
                          aria-label="Save conversation title"
                          disabled={savingTitle}
                          onClick={() => void saveRename(conversation.id)}
                        >
                          {savingTitle ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Check className="h-3.5 w-3.5" />
                          )}
                        </Button>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7"
                          aria-label="Cancel rename"
                          disabled={savingTitle}
                          onClick={cancelRename}
                        >
                          <X className="h-3.5 w-3.5" />
                        </Button>
                      </>
                    ) : (
                      <>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7 opacity-70 hover:opacity-100 xl:opacity-0 xl:group-hover:opacity-100"
                          aria-label="Rename conversation"
                          onClick={() => beginRename(conversation)}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7 text-destructive opacity-70 hover:bg-destructive/10 hover:text-destructive xl:opacity-0 xl:group-hover:opacity-100"
                          aria-label="Delete conversation"
                          onClick={() =>
                            setConfirmation({
                              type: "delete",
                              conversationId: conversation.id,
                            })
                          }
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </aside>

      <div className="relative flex h-full min-h-0 min-w-0 flex-col overflow-hidden rounded-xl border bg-card">
        <header className="flex items-center gap-3 border-b px-4 py-3.5">
          <div className="rounded-lg bg-primary/10 p-2">
            <Bot className="h-4 w-4 text-primary" />
          </div>
          <div>
            <h2 className="text-sm font-semibold">Ticket Assistant</h2>
            <p className="text-xs text-muted-foreground">
              Investigates this ticket using its details and relevant support
              knowledge.
            </p>
          </div>
          <div className="ml-auto flex items-center gap-1">
            {activeConversationId && (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setConfirmation({
                      type: "clear",
                      conversationId: activeConversationId,
                    })
                  }
                >
                  Clear
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    const title =
                      conversations.find((c) => c.id === activeConversationId)
                        ?.title || "Ticket conversation";
                    const escapeHtml = (value: string) =>
                      value.replace(
                        /[&<>"']/g,
                        (character) =>
                          ({
                            "&": "&amp;",
                            "<": "&lt;",
                            ">": "&gt;",
                            '"': "&quot;",
                            "'": "&#39;",
                          })[character]!,
                      );
                    const html = `<!doctype html><html><head><title>${escapeHtml(title)}</title><style>body{font:14px Arial;padding:32px;color:#111}h1{font-size:22px}.user{font-weight:bold;margin-top:20px}.assistant{margin:8px 0 20px;white-space:pre-wrap;line-height:1.6}</style></head><body><h1>${escapeHtml(title)}</h1>${messages.map((message) => `<p class="user">${message.role === "user" ? "You" : "Assistant"}</p><div class="assistant">${escapeHtml(message.content)}</div>`).join("")}</body></html>`;
                    const printWindow = window.open("", "_blank");
                    if (printWindow) {
                      printWindow.document.write(html);
                      printWindow.document.close();
                      printWindow.focus();
                      printWindow.print();
                    } else
                      toast.error("Allow pop-ups to export this conversation.");
                  }}
                >
                  Export PDF
                </Button>
              </>
            )}
            {loadingHistory && (
              <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
            )}
          </div>
        </header>

        <div
          ref={messageScrollRef}
          className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain p-4 sm:p-6"
        >
          {messages.length === 0 && (
            <div className="mx-auto flex max-w-md flex-col items-center py-16 text-center">
              <div className="rounded-2xl bg-primary/10 p-3">
                <Sparkles className="h-5 w-5 text-primary" />
              </div>
              <h3 className="mt-4 text-sm font-semibold">
                What would you like to investigate?
              </h3>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                Ask about the complaint, ticket history, triage decision,
                applicable support policy, or how to respond to the customer.
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {[
                  "Summarize the customer's issue",
                  "Why was this ticket routed to this team?",
                  "What support policy applies?",
                  "What follow-up questions should I ask the customer?",
                  "What should I tell the internal team to move this forward?",
                ].map((question) => (
                  <button
                    key={question}
                    type="button"
                    onClick={() => setDraft(question)}
                    className="rounded-full border px-3 py-1.5 text-xs text-muted-foreground hover:bg-muted hover:text-foreground"
                  >
                    {question}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((message) => (
            <div
              key={message.id}
              className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                onContextMenu={(event) => {
                  event.preventDefault();
                  setMessageContextMenu({
                    x: Math.min(event.clientX, window.innerWidth - 180),
                    y: Math.min(event.clientY, window.innerHeight - 70),
                    content: message.content,
                  });
                }}
                className={`max-w-[88%] select-text rounded-2xl px-4 py-3 ${message.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted/70"}`}
              >
                <p className="whitespace-pre-wrap text-sm leading-6">
                  {message.content}
                </p>
                {message.localStatus === "failed" && (
                  <p className="mt-1 text-xs text-red-300">
                    Not sent — edit the message and try again.
                  </p>
                )}
                {message.role !== "user" && message.citations?.length > 0 && (
                  <details className="mt-3 border-t border-border/70 pt-2">
                    <summary className="cursor-pointer text-xs font-medium text-muted-foreground">
                      Supporting evidence ({message.citations.length})
                    </summary>
                    <div className="mt-2 space-y-2">
                      {message.citations.map((citation, index) => (
                        <div
                          key={`${citation.url || citation.citation || index}`}
                          className="rounded-lg border bg-background/70 p-2.5"
                        >
                          {citation.url ? (
                            <a
                              href={citation.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-xs font-medium text-primary hover:underline"
                            >
                              {citationTitle(citation)}
                            </a>
                          ) : (
                            <p className="text-xs font-medium">
                              {citationTitle(citation)}
                            </p>
                          )}
                          {citation.excerpt && (
                            <p className="mt-1 line-clamp-4 text-xs leading-5 text-muted-foreground">
                              {citation.excerpt}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            </div>
          ))}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Reviewing ticket context…
            </div>
          )}
        </div>

        <form
          onSubmit={sendMessage}
          className="shrink-0 border-t bg-card p-3 sm:p-4"
        >
          <Textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Ask about this ticket…"
            rows={3}
            maxLength={10000}
            disabled={sending}
            className="max-h-56 min-h-[76px] resize-y"
          />
          <div className="mt-2 flex items-center justify-between gap-3">
            <p className="text-[11px] text-muted-foreground">
              Ticket-scoped conversation · Recommendations require agent review.
            </p>
            <Button type="submit" size="sm" disabled={!draft.trim() || sending}>
              {sending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Send className="mr-2 h-4 w-4" />
              )}
              Send
            </Button>
          </div>
        </form>

        {messageContextMenu && (
          <div
            role="menu"
            aria-label="Message actions"
            className="fixed z-[100] min-w-40 rounded-md border bg-popover p-1 text-popover-foreground shadow-md"
            style={{ left: messageContextMenu.x, top: messageContextMenu.y }}
            onClick={(event) => event.stopPropagation()}
          >
            <button
              type="button"
              role="menuitem"
              onClick={() => void copyMessage()}
              className="flex w-full items-center gap-2 rounded-sm px-3 py-2 text-left text-sm hover:bg-accent"
            >
              <Copy className="h-4 w-4" />
              Copy message
            </button>
          </div>
        )}
      </div>

      {confirmation && (
        <div
          className="fixed inset-0 z-[110] flex items-center justify-center bg-black/50 p-4"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !confirming)
              setConfirmation(null);
          }}
        >
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="ticket-chat-confirm-title"
            aria-describedby="ticket-chat-confirm-description"
            className="w-full max-w-md rounded-xl border bg-card p-5 shadow-xl"
          >
            <h3
              id="ticket-chat-confirm-title"
              className="text-base font-semibold"
            >
              {confirmation.type === "delete"
                ? "Delete conversation?"
                : "Clear conversation messages?"}
            </h3>
            <p
              id="ticket-chat-confirm-description"
              className="mt-2 text-sm leading-6 text-muted-foreground"
            >
              {confirmation.type === "delete"
                ? "Are you sure you want to delete this conversation? This action cannot be undone."
                : "Are you sure you want to clear all messages in this conversation? The conversation itself will remain."}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                disabled={confirming}
                onClick={() => setConfirmation(null)}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={confirming}
                onClick={() => void runConfirmation()}
              >
                {confirming && (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                )}
                {confirmation.type === "delete"
                  ? "Delete conversation"
                  : "Clear messages"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
