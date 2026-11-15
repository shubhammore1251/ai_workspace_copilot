// "use client";

// import React, {
//   useCallback,
//   useEffect,
//   useRef,
//   useState,
//   type MouseEvent,
// } from "react";
// import Link from "next/link";
// import {
//   Bot,
//   Copy,
//   Download,
//   BookOpen,
//   Check,
//   ChevronDown,
//   ChevronUp,
//   FileSearch,
//   Loader2,
//   MessageSquarePlus,
//   SendHorizontal,
//   ShieldCheck,
//   TriangleAlert,
//   X,
//   Pencil,
//   Trash2,
//   Wrench,
//   ChevronDown as ChevronDownIcon,
//   PlugZap,
//   Search,
//   Paperclip,
//   FileText,
// } from "lucide-react";
// import {
//   CitationChips,
//   SourceList,
//   type Citation,
// } from "@/components/SourceCitations";
// import { Button } from "@/components/ui/button";
// import { Skeleton } from "@/components/ui/skeleton";
// import { Badge } from "@/components/ui/badge";
// import {
//   Popover,
//   PopoverContent,
//   PopoverTrigger,
// } from "@/components/ui/popover";
// import {
//   chatApi,
//   type ChatCitation,
//   type ChatConversation,
//   type ChatExecutionStatus,
//   type ChatMessage,
//   type ChatMessageFile,
// } from "@/lib/api/services/chat";
// import {
//   pendingActionsApi,
//   type PendingAction,
// } from "@/lib/api/services/pending-actions";
// import {
//   connectorsApi,
//   type ConnectorConnection,
// } from "@/lib/api/services/connectors";
// import {
//   automationRulesApi,
//   type AutomationAction,
// } from "@/lib/api/services/automations";
// import { currentUser } from "@/lib/mock-data";
// import { filesApi, type KnowledgeFile } from "@/lib/api/services/files";
// import { cn } from "@/lib/utils";

// type UiMessage = {
//   id: string;
//   role: "user" | "assistant";
//   text: string;
//   sources: Citation[];
//   error?: boolean;
//   files?: ChatMessageFile[];
//   toolSelection?: { connection_id: string; action_name: string } | null;
// };
// type Phase =
//   | "queued"
//   | "planning"
//   | "retrieving"
//   | "generating"
//   | "finalizing"
//   | null;
// const PAGE_SIZE = 30;
// const CONVERSATION_PAGE_SIZE = 30;
// const suggestions = [
//   "What is our refund policy?",
//   "Summarize the key points in my uploaded documents.",
//   "What are the escalation criteria for customer issues?",
// ];

// function toCitation(source: ChatCitation): Citation {
//   return {
//     document:
//       source.filename || source.title || source.source || "Knowledge source",
//     excerpt: source.citation || source.location || "Retrieved source",
//     reference: source.location || source.url || "Workspace knowledge",
//     ...(source.url ? { url: source.url } : {}),
//     ...(typeof source.score === "number" ? { score: source.score } : {}),
//   };
// }
// function extractInlineWebCitations(content: string): {
//   text: string;
//   citations: Citation[];
// } {
//   const citations: Citation[] = [];
//   const pattern = /\[\s*Web:\s*(.*?)\s*\((https?:\/\/[^\s)]+)\)\s*\]/gi;
//   const text = content
//     .replace(pattern, (_match, title: string, url: string) => {
//       const normalizedUrl = url.replace(/[.,!?;:]+$/, "");
//       citations.push({
//         document:
//           title
//             .trim()
//             .replace(/[|–—-]\s*$/, "")
//             .trim() || new URL(normalizedUrl).hostname,
//         excerpt: "Web source",
//         reference: normalizedUrl,
//         url: normalizedUrl,
//       });
//       return "";
//     })
//     .replace(/[ \t]+\n/g, "\n")
//     .replace(/\n{3,}/g, "\n\n");
//   return { text: text.trim(), citations };
// }

// function mergeCitations(primary: Citation[], inline: Citation[]) {
//   const merged = [...primary];
//   const seen = new Set(primary.map((source) => source.url || source.reference));
//   for (const source of inline) {
//     const key = source.url || source.reference;
//     if (!seen.has(key)) {
//       seen.add(key);
//       merged.push(source);
//     }
//   }
//   return merged;
// }

// function mapMessage(
//   message: ChatMessage,
//   citations: Citation[] = [],
// ): UiMessage {
//   const inline = extractInlineWebCitations(message.content);
//   return {
//     id: message.id,
//     role: message.role === "user" ? "user" : "assistant",
//     text: inline.text,
//     toolSelection: message.tool_selection ?? null,
//     sources: mergeCitations(citations, inline.citations),
//     files: Array.isArray(message.files)
//       ? message.files.map((file) => ({
//           id: file.id,
//           original_filename: file.original_filename || "Uploaded file",
//           size_bytes: file.size_bytes || 0,
//           ingestion_status: file.ingestion_status || "pending",
//           download_url: file.download_url,
//         }))
//       : [],
//   };
// }
// function errorText(error: unknown) {
//   return error instanceof Error && error.message
//     ? error.message
//     : "Something went wrong while contacting the assistant. Please try again.";
// }
// function renderMessageContent(content: string) {
//   const pattern = /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>]+)/g;
//   const parts = content.split(pattern);
//   const trimUrl = (value: string) =>
//     value.replace(/[.,!?;:]+$/, "").replace(/[)\]}>]+$/, "");

//   return parts.map((part, index) => {
//     if (!part) return null;
//     const markdownLink = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
//     if (markdownLink) {
//       const url = trimUrl(markdownLink[2]);
//       return (
//         <a
//           key={index}
//           href={url}
//           target="_blank"
//           rel="noopener noreferrer"
//           className="font-medium text-primary underline decoration-primary/50 underline-offset-2 break-all hover:decoration-primary"
//         >
//           {markdownLink[1]}
//         </a>
//       );
//     }
//     if (/^https?:\/\//i.test(part)) {
//       const url = trimUrl(part);
//       const trailing = part.slice(url.length);
//       return (
//         <span key={index}>
//           <a
//             href={url}
//             target="_blank"
//             rel="noopener noreferrer"
//             className="font-medium text-primary underline decoration-primary/50 underline-offset-2 break-all hover:decoration-primary"
//           >
//             {url}
//           </a>
//           {trailing}
//         </span>
//       );
//     }
//     return <span key={index}>{part}</span>;
//   });
// }

// function formatJson(value: Record<string, unknown>) {
//   const entries = Object.entries(value || {});
//   if (!entries.length) return "No additional arguments";
//   return entries
//     .map(
//       ([key, item]) =>
//         `${key}: ${typeof item === "string" ? item : JSON.stringify(item)}`,
//     )
//     .join("\n");
// }

// function buildConversationTitle(question: string, answer: string) {
//   const clean = (value: string) =>
//     value
//       .replace(/```[\s\S]*?```/g, " ")
//       .replace(/https?:\/\/\S+/g, " ")
//       .replace(/\s+/g, " ")
//       .trim();
//   const q = clean(question).replace(/[?!.]+$/, "");
//   const a = clean(answer).split(/[.!?]/)[0] || "";
//   const questionWords = q.split(" ").filter(Boolean).slice(0, 7);
//   const answerWords = a.split(" ").filter(Boolean).slice(0, 5);
//   const combined = [...questionWords, ...answerWords].join(" ");
//   return combined.length > 58
//     ? `${combined.slice(0, 55).trimEnd()}…`
//     : combined || "New chat";
// }

// function friendlyProviderName(provider: string) {
//   const names: Record<string, string> = {
//     gmail: "Gmail",
//     googlesheets: "Google Sheets",
//     googledrive: "Google Drive",
//     trello: "Trello",
//     microsoft_teams: "Microsoft Teams",
//     jira: "Jira",
//     googlecalendar: "Google Calendar",
//     slack: "Slack",
//     outlook: "Outlook",
//     notion: "Notion",
//     hubspot: "HubSpot",
//     zendesk: "Zendesk",
//   };
//   return (
//     names[provider] ||
//     provider.replace(/[_-]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())
//   );
// }

// function friendlyActionName(name: string) {
//   const labels: Record<string, string> = {
//     GMAIL_FETCH_EMAILS: "Fetch emails",
//     GMAIL_SEARCH_EMAILS: "Search emails",
//     GMAIL_GET_EMAIL: "Read email",
//     GMAIL_SEND_EMAIL: "Send email",
//     GMAIL_CREATE_DRAFT: "Create draft",
//     GMAIL_SEND_DRAFT: "Send draft",
//     SLACK_LIST_CONVERSATIONS: "List channels",
//     SLACK_FETCH_CONVERSATION_HISTORY: "Read channel messages",
//     SLACK_SEARCH_MESSAGES: "Search messages",
//     SLACK_CHAT_POST_MESSAGE: "Post message",
//     SLACK_REPLY_TO_MESSAGE: "Reply to message",
//     SLACK_ADD_REACTION: "Add reaction",
//   };
//   return (
//     labels[name] ??
//     name
//       .replace(/^[A-Z0-9]+_/, "")
//       .replace(/_/g, " ")
//       .toLowerCase()
//       .replace(/\\b\\w/g, (character) => character.toUpperCase())
//   );
// }

// function actionOutcomeText(action: PendingAction): string {
//   const args = action.arguments ?? {};
//   const provider = action.provider.toLowerCase();
//   if (provider === "gmail" || provider === "google_mail") {
//     const recipient = String(args.recipient_email ?? args.to ?? "").trim();
//     return recipient
//       ? `Email sent successfully to ${recipient}.`
//       : "Email sent successfully.";
//   }
//   if (provider === "slack") {
//     const channel = String(
//       args.channel_name ?? args.channel ?? args.channel_id ?? "",
//     ).trim();
//     return channel
//       ? `Slack message posted successfully in ${channel.startsWith("#") ? channel : `#${channel}`}.`
//       : "Slack message posted successfully.";
//   }
//   return `${friendlyProviderName(action.provider)} action completed successfully.`;
// }

// function isRedundantToolStatusMessage(message: UiMessage): boolean {
//   if (message.role !== "assistant" || message.error) return false;

//   const content = message.text.trim();
//   return (
//     /saved in pending actions and is awaiting your approval/i.test(content) ||
//     /action completed successfully:\s*(gmail|google_mail|slack|outlook|googlesheets|googledrive)\s*[·:-]\s*[A-Z0-9_]+/i.test(
//       content,
//     ) ||
//     /^(gmail|google_mail|slack|outlook|googlesheets|googledrive)\s*[·:-]\s*[A-Z0-9_]+.*\b(saved in pending actions|awaiting your approval)\b/i.test(
//       content,
//     )
//   );
// }

// export default function ChatPage() {
//   const [conversations, setConversations] = useState<ChatConversation[]>([]);
//   const [conversationOffset, setConversationOffset] = useState(0);
//   const [hasMoreConversations, setHasMoreConversations] = useState(true);
//   const [loadingConversations, setLoadingConversations] = useState(false);
//   const [typingTitleId, setTypingTitleId] = useState<string | null>(null);
//   const [editingConversationId, setEditingConversationId] = useState<
//     string | null
//   >(null);
//   const [editingTitle, setEditingTitle] = useState("");
//   const [conversationActionBusy, setConversationActionBusy] = useState<
//     string | null
//   >(null);
//   const [conversationPendingDelete, setConversationPendingDelete] =
//     useState<ChatConversation | null>(null);
//   const [conversationId, setConversationId] = useState<string | null>(null);
//   const [messages, setMessages] = useState<UiMessage[]>([]);
//   const [input, setInput] = useState("");
//   const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
//   const fileInputRef = useRef<HTMLInputElement>(null);
//   const [availableTools, setAvailableTools] = useState<ConnectorConnection[]>(
//     [],
//   );
//   const [toolsLoading, setToolsLoading] = useState(false);
//   const [toolsOpen, setToolsOpen] = useState(false);
//   const [selectedTool, setSelectedTool] = useState<ConnectorConnection | null>(
//     null,
//   );
//   const [availableActions, setAvailableActions] = useState<AutomationAction[]>(
//     [],
//   );
//   const [actionsLoading, setActionsLoading] = useState(false);
//   const [selectedAction, setSelectedAction] = useState<AutomationAction | null>(
//     null,
//   );
//   const [phase, setPhase] = useState<Phase>(null);
//   const [phaseIndex, setPhaseIndex] = useState(0);
//   const [activeSources, setActiveSources] = useState<Citation[]>([]);
//   const [loadingHistory, setLoadingHistory] = useState(true);
//   const [loadingOlder, setLoadingOlder] = useState(false);
//   const [hasOlderMessages, setHasOlderMessages] = useState(false);
//   const [nextMessageCursor, setNextMessageCursor] = useState<string | null>(
//     null,
//   );
//   const [pendingActions, setPendingActions] = useState<PendingAction[]>([]);
//   const [actionBusy, setActionBusy] = useState<string | null>(null);
//   const [pageError, setPageError] = useState<string | null>(null);
//   const [messageMenu, setMessageMenu] = useState<{
//     x: number;
//     y: number;
//     text: string;
//   } | null>(null);
//   const longPressTimer = useRef<number | null>(null);
//   const endRef = useRef<HTMLDivElement>(null);
//   const inputRef = useRef<HTMLTextAreaElement>(null);
//   const busyRef = useRef(false);
//   const pollRef = useRef(false);

//   const refreshConversations = useCallback(
//     async (reset = true) => {
//       setLoadingConversations(true);
//       try {
//         const offset = reset ? 0 : conversationOffset;
//         const response = await chatApi.listConversations({
//           limit: CONVERSATION_PAGE_SIZE,
//           offset,
//         });
//         const items = response.items ?? [];
//         setConversations((current) =>
//           reset
//             ? items
//             : [
//                 ...current,
//                 ...items.filter(
//                   (item) => !current.some((old) => old.id === item.id),
//                 ),
//               ],
//         );
//         setConversationOffset(offset + items.length);
//         setHasMoreConversations(offset + items.length < response.total);
//         return items;
//       } finally {
//         setLoadingConversations(false);
//       }
//     },
//     [conversationOffset],
//   );

//   const loadActions = useCallback(async (id: string) => {
//     try {
//       const actions = await pendingActionsApi.list({
//         status: "all",
//         limit: 100,
//       });
//       setPendingActions(
//         actions.filter((action) => action.conversation_id === id),
//       );
//     } catch {
//       setPendingActions([]);
//     }
//   }, []);

//   const resumeExecutions = useCallback(
//     async (id: string, executions: ChatExecutionStatus[]) => {
//       if (pollRef.current) return;
//       const active = executions.filter(
//         (item) => item.status === "queued" || item.status === "running",
//       );
//       if (!active.length) return;
//       pollRef.current = true;
//       setPhase("queued");
//       try {
//         for (const execution of active) {
//           for (let attempt = 0; attempt < 120; attempt += 1) {
//             await new Promise((resolve) => window.setTimeout(resolve, 1500));
//             const status = await chatApi.getExecution(
//               id,
//               execution.execution_id,
//             );
//             if (
//               status.status === "completed" ||
//               status.status === "failed" ||
//               status.status === "cancelled"
//             ) {
//               const [history] = await Promise.all([
//                 chatApi.getInitialHistory(id, PAGE_SIZE),
//                 loadActions(id),
//               ]);
//               const rows = [...(history.data ?? [])].sort(
//                 (a, b) =>
//                   new Date(a.created_at).getTime() -
//                   new Date(b.created_at).getTime(),
//               );
//               setMessages(
//                 rows.map((message) =>
//                   mapMessage(
//                     message,
//                     status.assistant_message?.id === message.id
//                       ? (status.citations ?? []).map(toCitation)
//                       : [],
//                   ),
//                 ),
//               );
//               if (status.status !== "completed")
//                 setPageError(
//                   status.error ||
//                     "The assistant could not complete this request.",
//                 );
//               break;
//             }
//             setPhase(status.status === "queued" ? "queued" : "retrieving");
//           }
//         }
//       } catch (error) {
//         setPageError(errorText(error));
//       } finally {
//         pollRef.current = false;
//         setPhase(null);
//       }
//     },
//     [loadActions],
//   );

//   const loadConversation = useCallback(
//     async (id: string) => {
//       setLoadingHistory(true);
//       setPageError(null);
//       setMessages([]);
//       setPendingActions([]);
//       try {
//         const [detail, history, executionResponse] = await Promise.all([
//           chatApi.getConversation(id),
//           chatApi.getInitialHistory(id, PAGE_SIZE),
//           chatApi.listExecutions(id, 100),
//           loadActions(id),
//         ]);
//         const citationByMessage = new Map<string, Citation[]>();
//         for (const execution of executionResponse.items ?? [])
//           if (execution.assistant_message?.id)
//             citationByMessage.set(
//               execution.assistant_message.id,
//               (execution.citations ?? []).map(toCitation),
//             );
//         const rows = history.data?.length
//           ? history.data
//           : (detail.messages ?? []);
//         const ordered = [...rows].sort(
//           (a, b) =>
//             new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
//         );
//         const mapped = ordered.map((message) =>
//           mapMessage(message, citationByMessage.get(message.id) ?? []),
//         );
//         setConversationId(id);
//         setMessages(mapped);
//         setActiveSources(
//           [...mapped].reverse().find((item) => item.sources.length)?.sources ??
//             [],
//         );
//         setHasOlderMessages(Boolean(history.pagination?.has_more));
//         setNextMessageCursor(history.pagination?.next_cursor ?? null);
//         void resumeExecutions(id, executionResponse.items ?? []);
//       } catch (error) {
//         setPageError(errorText(error));
//       } finally {
//         setLoadingHistory(false);
//       }
//     },
//     [loadActions, resumeExecutions],
//   );

//   useEffect(() => {
//     let cancelled = false;
//     (async () => {
//       try {
//         const items = await refreshConversations(true);
//         if (!cancelled && items?.length) await loadConversation(items[0].id);
//       } catch (error) {
//         if (!cancelled) setPageError(errorText(error));
//       } finally {
//         if (!cancelled) setLoadingHistory(false);
//       }
//     })();
//     return () => {
//       cancelled = true;
//     };
//   }, []); // initial load only

//   useEffect(() => {
//     let cancelled = false;
//     setToolsLoading(true);
//     connectorsApi
//       .connections()
//       .then(async ({ connections }) => {
//         const general = (connections ?? []).filter(
//           (connection) => connection.purpose === "general",
//         );
//         const verified = await Promise.all(
//           general.map(async (connection) => {
//             try {
//               return await connectorsApi.connectionStatus(connection.id);
//             } catch {
//               return null;
//             }
//           }),
//         );
//         if (!cancelled)
//           setAvailableTools(
//             verified.filter((connection): connection is ConnectorConnection =>
//               Boolean(connection && connection.status === "connected"),
//             ),
//           );
//       })
//       .catch(() => {
//         if (!cancelled) setAvailableTools([]);
//       })
//       .finally(() => {
//         if (!cancelled) setToolsLoading(false);
//       });
//     return () => {
//       cancelled = true;
//     };
//   }, []);

//   useEffect(() => {
//     let cancelled = false;
//     if (!selectedTool) {
//       setAvailableActions([]);
//       setSelectedAction(null);
//       return;
//     }
//     setActionsLoading(true);
//     setAvailableActions([]);
//     setSelectedAction(null);
//     automationRulesApi
//       .actions(selectedTool.id)
//       .then((result) => {
//         if (!cancelled) setAvailableActions(result.actions);
//       })
//       .catch(() => {
//         if (!cancelled) setAvailableActions([]);
//       })
//       .finally(() => {
//         if (!cancelled) setActionsLoading(false);
//       });
//     return () => {
//       cancelled = true;
//     };
//   }, [selectedTool]);

//   useEffect(() => {
//     if (phase) {
//       const timer = window.setInterval(
//         () => setPhaseIndex((value) => (value + 1) % 4),
//         2600,
//       );
//       return () => window.clearInterval(timer);
//     }
//     setPhaseIndex(0);
//   }, [phase]);
//   useEffect(() => {
//     endRef.current?.scrollIntoView({ behavior: "smooth" });
//   }, [messages, phase]);

//   const loadOlderMessages = async () => {
//     if (!conversationId || !nextMessageCursor || loadingOlder) return;
//     setLoadingOlder(true);
//     try {
//       const page = await chatApi.getOlderMessages(
//         conversationId,
//         nextMessageCursor,
//         PAGE_SIZE,
//       );
//       const older = [...(page.data ?? [])].sort(
//         (a, b) =>
//           new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
//       );
//       setMessages((current) => [
//         ...older.map((message) => mapMessage(message)),
//         ...current,
//       ]);
//       setHasOlderMessages(Boolean(page.pagination?.has_more));
//       setNextMessageCursor(page.pagination?.next_cursor ?? null);
//     } catch (error) {
//       setPageError(errorText(error));
//     } finally {
//       setLoadingOlder(false);
//     }
//   };

//   const startNewConversation = () => {
//     if (busyRef.current) return;
//     setConversationId(null);
//     setMessages([]);
//     setPendingActions([]);
//     setActiveSources([]);
//     setInput("");
//     setPageError(null);
//     setPhase(null);
//     setHasOlderMessages(false);
//     setNextMessageCursor(null);
//     inputRef.current?.focus();
//   };

//   const beginRenameConversation = (conversation: ChatConversation) => {
//     setEditingConversationId(conversation.id);
//     setEditingTitle(conversation.title || "New chat");
//   };

//   const cancelRenameConversation = () => {
//     setEditingConversationId(null);
//     setEditingTitle("");
//   };

//   const saveConversationTitle = async (id: string) => {
//     const title = editingTitle.trim();
//     if (!title || conversationActionBusy) return;
//     const previous =
//       conversations.find((item) => item.id === id)?.title ?? "New chat";
//     setConversationActionBusy(id);
//     setConversations((current) =>
//       current.map((item) => (item.id === id ? { ...item, title } : item)),
//     );
//     try {
//       await chatApi.updateConversationTitle(id, title);
//       cancelRenameConversation();
//     } catch (error) {
//       setConversations((current) =>
//         current.map((item) =>
//           item.id === id ? { ...item, title: previous } : item,
//         ),
//       );
//       setPageError(errorText(error));
//     } finally {
//       setConversationActionBusy(null);
//     }
//   };

//   const deleteConversation = async () => {
//     const conversation = conversationPendingDelete;
//     if (!conversation || conversationActionBusy) return;
//     setConversationActionBusy(conversation.id);
//     try {
//       await chatApi.deleteConversation(conversation.id);
//       setConversationPendingDelete(null);
//       const remaining = conversations.filter(
//         (item) => item.id !== conversation.id,
//       );
//       setConversations(remaining);
//       if (editingConversationId === conversation.id) cancelRenameConversation();
//       if (conversationId === conversation.id) {
//         if (remaining.length) {
//           await loadConversation(remaining[0].id);
//         } else {
//           startNewConversation();
//           setLoadingHistory(false);
//         }
//       }
//       setPageError(null);
//     } catch (error) {
//       setPageError(errorText(error));
//     } finally {
//       setConversationActionBusy(null);
//     }
//   };

//   const waitForExecution = async (id: string, executionId: string) => {
//     for (let attempt = 0; attempt < 120; attempt += 1) {
//       await new Promise((resolve) => window.setTimeout(resolve, 1500));
//       const status: ChatExecutionStatus = await chatApi.getExecution(
//         id,
//         executionId,
//       );
//       if (status.status === "completed") {
//         if (!status.assistant_message)
//           throw new Error(
//             "The assistant finished without returning a message.",
//           );
//         return {
//           message: status.assistant_message,
//           userMessage: status.user_message,
//           citations: (status.citations ?? []).map(toCitation),
//         };
//       }
//       if (status.status === "failed" || status.status === "cancelled")
//         throw new Error(
//           status.error || "The assistant could not complete this request.",
//         );
//       setPhase(status.status === "queued" ? "queued" : "retrieving");
//     }
//     throw new Error(
//       "The assistant is taking longer than expected. Check this conversation again shortly.",
//     );
//   };

//   const ask = async (rawText: string) => {
//     const requestText = rawText.trim();
//     const filesToUpload = [...selectedFiles];
//     if ((!requestText && !filesToUpload.length) || busyRef.current) return;

//     const messageText =
//       requestText ||
//       `Uploaded ${filesToUpload.map((file) => file.name).join(", ")}`;
//     const text = messageText;

//     busyRef.current = true;
//     setPageError(null);
//     setInput("");
//     if (inputRef.current) {
//       inputRef.current.style.height = "44px";
//       inputRef.current.style.overflowY = "hidden";
//     }

//     const localMessageId = `local-${Date.now()}`;
//     setMessages((current) => [
//       ...current,
//       {
//         id: localMessageId,
//         role: "user",
//         text,
//         sources: [],
//         files: filesToUpload.map((file, index) => ({
//           id: `local-file-${index}`,
//           original_filename: file.name,
//           size_bytes: file.size,
//           ingestion_status: "pending",
//         })),
//       },
//     ]);
//     setPhase("planning");

//     let conversation = conversationId;
//     let uploadedFiles: KnowledgeFile[] = [];
//     let messageAccepted = false;

//     try {
//       if (!conversation) {
//         const created = await chatApi.createConversation({ title: "New chat" });
//         conversation = created.id;
//         setConversationId(conversation);
//         setConversations((current) => [
//           { ...created, title: "New chat" },
//           ...current.filter((item) => item.id !== created.id),
//         ]);
//       }

//       try {
//         for (const file of filesToUpload) {
//           const form = new FormData();
//           form.append("file", file);
//           form.append("scope", "conversation");
//           form.append("conversation_id", conversation);
//           uploadedFiles.push(await filesApi.upload(form));
//         }

//         const accepted = await chatApi.sendMessage(
//           conversation,
//           text,
//           uploadedFiles.map((file) => file.id),
//           selectedTool?.id ?? null,
//           selectedAction?.name ?? null,
//         );
//         messageAccepted = true;
//         setSelectedTool(null);
//         setSelectedAction(null);
//         setSelectedFiles([]);
//         if (fileInputRef.current) fileInputRef.current.value = "";

//         setMessages((current) => [
//           ...current.filter((item) => item.id !== localMessageId),
//           mapMessage(accepted.user_message),
//         ]);

//         setPhase("retrieving");
//         const result = await waitForExecution(
//           conversation,
//           accepted.execution_id,
//         );
//         setPhase("finalizing");
//         const assistantUiMessage = mapMessage(result.message, result.citations);
//         setMessages((current) => [
//           ...current.map((item) =>
//             item.id === accepted.user_message.id
//               ? mapMessage(result.userMessage)
//               : item,
//           ),
//           assistantUiMessage,
//         ]);
//         setActiveSources(assistantUiMessage.sources);

//         const generatedTitle = buildConversationTitle(
//           text,
//           result.message.content,
//         );
//         setTypingTitleId(conversation);
//         setConversations((current) =>
//           current.map((item) =>
//             item.id === conversation ? { ...item, title: "" } : item,
//           ),
//         );
//         for (let index = 1; index <= generatedTitle.length; index += 1) {
//           const partialTitle = generatedTitle.slice(0, index);
//           setConversations((current) =>
//             current.map((item) =>
//               item.id === conversation
//                 ? { ...item, title: partialTitle }
//                 : item,
//             ),
//           );
//           await new Promise((resolve) => window.setTimeout(resolve, 28));
//         }
//         await chatApi.updateConversationTitle(conversation, generatedTitle);
//         setTypingTitleId(null);
//         await loadActions(conversation);
//         void refreshConversations(true);
//       } catch (error) {
//         // Clean up staged uploads only if the chat message was not accepted.
//         // Once accepted, the message owns the files even if AI execution fails.
//         if (!messageAccepted) {
//           await Promise.all(
//             uploadedFiles.map((file) =>
//               filesApi
//                 .delete(file.id, { conversation_id: conversation })
//                 .catch(() => null),
//             ),
//           );
//         }
//         throw error;
//       }
//     } catch (error) {
//       setMessages((current) => [
//         ...current,
//         {
//           id: `error-${Date.now()}`,
//           role: "assistant",
//           text: errorText(error),
//           sources: [],
//           error: true,
//         },
//       ]);
//     } finally {
//       setPhase(null);
//       busyRef.current = false;
//       inputRef.current?.focus();
//     }
//   };

//   const decideAction = async (
//     action: PendingAction,
//     decision: "approve" | "deny",
//   ) => {
//     if (actionBusy) return;

//     setActionBusy(action.id);

//     try {
//       const response =
//         decision === "approve"
//           ? await pendingActionsApi.approve(action.id)
//           : await pendingActionsApi.deny(action.id);

//       setPendingActions((current) =>
//         current.map((item) => (item.id === action.id ? response.action : item)),
//       );

//       setPageError(null);
//     } catch (error) {
//       setPageError(errorText(error));
//       await loadActions(action.conversation_id || conversationId || "");
//     } finally {
//       setActionBusy(null);
//     }
//   };

//   const exportConversation = () => {
//     const title =
//       conversations.find((item) => item.id === conversationId)?.title ||
//       "Chat export";
//     const html = `<!doctype html><html><head><title>${title}</title><style>body{font:14px Arial,sans-serif;padding:32px;color:#111}h1{font-size:22px}.role{font-weight:700;margin-top:22px}.message{white-space:pre-wrap;line-height:1.55;margin:8px 0 20px}</style></head><body><h1>${title.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]!)}</h1>${messages.map((message) => `<div class="role">${message.role === "user" ? "You" : "Assistant"}</div><div class="message">${message.text.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]!)}</div>`).join("")}</body></html>`;
//     const printWindow = window.open("", "_blank");
//     if (!printWindow) return;
//     printWindow.document.write(html);
//     printWindow.document.close();
//     printWindow.focus();
//     printWindow.print();
//   };

//   const showMessageMenu = (event: MouseEvent, message: UiMessage) => {
//     event.preventDefault();
//     setMessageMenu({
//       x: Math.min(event.clientX, window.innerWidth - 190),
//       y: Math.min(event.clientY, window.innerHeight - 70),
//       text: message.text,
//     });
//   };

//   const clearLongPress = () => {
//     if (longPressTimer.current) window.clearTimeout(longPressTimer.current);
//     longPressTimer.current = null;
//   };

//   const copyMessage = async (text: string) => {
//     try {
//       await navigator.clipboard.writeText(text);
//       setMessageMenu(null);
//     } catch {
//       setPageError("Unable to copy this message. Check clipboard permissions.");
//       setMessageMenu(null);
//     }
//   };

//   const phaseLabels = [
//     "Planning the request",
//     "Searching your workspace knowledge",
//     "Preparing an evidence-based response",
//     "Finalizing the answer",
//   ];
//   const phaseIcons = [FileSearch, FileSearch, Loader2, ShieldCheck];
//   const PhaseIcon = phaseIcons[phaseIndex];

//   return (
//     <div className="grid h-[calc(100vh-8rem)] min-h-[560px] grid-cols-1 gap-4 lg:grid-cols-[250px_minmax(0,1fr)_300px]">
//       <aside className="hidden min-h-0 flex-col rounded-2xl border bg-card p-3 shadow-card lg:flex">
//         <Button
//           variant="outline"
//           size="sm"
//           className="justify-start"
//           onClick={startNewConversation}
//           disabled={!!phase}
//         >
//           <MessageSquarePlus className="mr-2 h-4 w-4" />
//           New conversation
//         </Button>
//         <div className="mt-4 flex items-center justify-between border-b px-2 pb-2">
//           <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
//             History
//           </p>
//           <span className="text-[10px] text-muted-foreground">
//             {conversations.length || ""}
//           </span>
//         </div>
//         <ul className="mt-1 min-h-0 flex-1 divide-y divide-border/60 overflow-y-auto text-sm">
//           {conversations.map((item) => (
//             <li
//               key={item.id}
//               className={cn(
//                 "group flex min-w-0 items-center gap-1 rounded-md px-1 py-1",
//                 item.id === conversationId && "bg-info-soft/70",
//               )}
//             >
//               {editingConversationId === item.id ? (
//                 <div className="flex min-w-0 flex-1 items-center gap-1 px-1 py-1">
//                   <input
//                     autoFocus
//                     value={editingTitle}
//                     maxLength={120}
//                     onChange={(event) => setEditingTitle(event.target.value)}
//                     onKeyDown={(event) => {
//                       if (event.key === "Enter") {
//                         event.preventDefault();
//                         void saveConversationTitle(item.id);
//                       }
//                       if (event.key === "Escape") cancelRenameConversation();
//                     }}
//                     aria-label="Conversation title"
//                     className="h-8 min-w-0 flex-1 rounded-md border bg-background px-2 text-xs outline-none focus:border-primary"
//                   />
//                   <button
//                     type="button"
//                     title="Save title"
//                     aria-label="Save title"
//                     disabled={
//                       !editingTitle.trim() || conversationActionBusy === item.id
//                     }
//                     onClick={() => void saveConversationTitle(item.id)}
//                     className="rounded p-1.5 text-primary hover:bg-background disabled:opacity-40"
//                   >
//                     <Check className="h-3.5 w-3.5" />
//                   </button>
//                   <button
//                     type="button"
//                     title="Cancel rename"
//                     aria-label="Cancel rename"
//                     onClick={cancelRenameConversation}
//                     className="rounded p-1.5 text-muted-foreground hover:bg-background"
//                   >
//                     <X className="h-3.5 w-3.5" />
//                   </button>
//                 </div>
//               ) : (
//                 <>
//                   <button
//                     type="button"
//                     onClick={() => void loadConversation(item.id)}
//                     disabled={
//                       !!phase || loadingHistory || !!conversationActionBusy
//                     }
//                     className={cn(
//                       "min-w-0 flex-1 truncate rounded-md px-2 py-2 text-left text-xs hover:bg-muted disabled:opacity-50",
//                       item.id === conversationId && "font-medium text-primary",
//                     )}
//                   >
//                     {typingTitleId === item.id ? (
//                       <span className="inline-block animate-pulse">
//                         {item.title || "New chat"}
//                         <span className="ml-0.5 animate-pulse">▍</span>
//                       </span>
//                     ) : (
//                       item.title || "New chat"
//                     )}
//                   </button>
//                   <div className="flex shrink-0 items-center opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
//                     <button
//                       type="button"
//                       title="Edit conversation title"
//                       aria-label={`Edit ${item.title || "conversation"} title`}
//                       disabled={!!conversationActionBusy}
//                       onClick={() => beginRenameConversation(item)}
//                       className="rounded p-1.5 text-muted-foreground hover:bg-background hover:text-foreground disabled:opacity-40"
//                     >
//                       <Pencil className="h-3.5 w-3.5" />
//                     </button>
//                     <button
//                       type="button"
//                       title="Delete conversation"
//                       aria-label={`Delete ${item.title || "conversation"}`}
//                       disabled={!!conversationActionBusy}
//                       onClick={() => setConversationPendingDelete(item)}
//                       className="rounded p-1.5 text-muted-foreground hover:bg-danger-soft hover:text-danger disabled:opacity-40"
//                     >
//                       <Trash2 className="h-3.5 w-3.5" />
//                     </button>
//                   </div>
//                 </>
//               )}
//             </li>
//           ))}
//           {loadingConversations &&
//             Array.from({ length: 3 }).map((_, i) => (
//               <li key={i} className="px-1 py-2">
//                 <Skeleton className="h-8 w-full" />
//               </li>
//             ))}
//           {!conversations.length && !loadingConversations && (
//             <li className="px-2 py-3 text-xs text-muted-foreground">
//               No conversations yet.
//             </li>
//           )}
//         </ul>
//         {hasMoreConversations && (
//           <Button
//             variant="ghost"
//             size="sm"
//             className="mt-2"
//             disabled={loadingConversations}
//             onClick={() => void refreshConversations(false)}
//           >
//             {loadingConversations ? (
//               <Loader2 className="mr-2 h-4 w-4 animate-spin" />
//             ) : (
//               <ChevronUp className="mr-2 h-4 w-4 rotate-180" />
//             )}
//             Load older chats
//           </Button>
//         )}
//         <div className="mt-3 border-t pt-3">
//           <Link
//             href="/knowledge"
//             className="block rounded-lg bg-info-soft p-2.5 text-xs hover:bg-accent"
//           >
//             <span className="flex items-center gap-1.5 font-semibold text-primary">
//               <BookOpen className="h-3.5 w-3.5" />
//               Company Knowledge
//             </span>
//             <span className="mt-0.5 block text-muted-foreground">
//               Shared across eligible conversations
//             </span>
//           </Link>
//         </div>
//       </aside>

//       <section className="flex min-h-0 flex-col rounded-2xl border bg-card shadow-card">
//         <header className="flex items-center justify-between border-b px-5 py-3.5">
//           <div className="flex items-center gap-2.5">
//             <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-ai text-primary-foreground">
//               <Bot className="h-4 w-4" />
//             </span>
//             <div>
//               <h1 className="text-sm font-semibold">Knowledge Assistant</h1>
//               <p className="text-xs text-muted-foreground">
//                 Answers grounded in your indexed workspace knowledge
//               </p>
//             </div>
//           </div>
//           <div className="flex items-center gap-2">
//             {loadingHistory && (
//               <span className="text-xs text-muted-foreground">
//                 Loading conversation…
//               </span>
//             )}
//             <Button
//               type="button"
//               size="sm"
//               variant="outline"
//               className="h-8 px-2.5 text-xs"
//               onClick={exportConversation}
//               disabled={!messages.length}
//             >
//               <Download className="mr-1.5 h-3.5 w-3.5" /> Export
//             </Button>
//             <Button
//               type="button"
//               size="sm"
//               variant="outline"
//               className="h-8 px-2.5 text-xs text-danger hover:text-danger"
//               onClick={() => {
//                 const active = conversations.find(
//                   (item) => item.id === conversationId,
//                 );
//                 if (active) setConversationPendingDelete(active);
//               }}
//               disabled={!messages.length || !!phase || !conversationId}
//             >
//               <Trash2 className="mr-1.5 h-3.5 w-3.5" /> Clear
//             </Button>
//           </div>
//         </header>
//         <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-5 py-5">
//           {pageError && (
//             <div
//               role="alert"
//               className="rounded-lg border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger"
//             >
//               {pageError}
//             </div>
//           )}
//           {loadingHistory && !messages.length && (
//             <div className="space-y-5">
//               {[0, 1, 2].map((i) => (
//                 <div key={i} className="flex gap-3">
//                   <Skeleton className="h-8 w-8 rounded-lg" />
//                   <div className="flex-1 space-y-2">
//                     <Skeleton className="h-4 w-3/4" />
//                     <Skeleton className="h-4 w-1/2" />
//                   </div>
//                 </div>
//               ))}
//             </div>
//           )}
//           {hasOlderMessages && !loadingHistory && (
//             <div className="flex justify-center">
//               <Button
//                 variant="ghost"
//                 size="sm"
//                 onClick={() => void loadOlderMessages()}
//                 disabled={loadingOlder}
//               >
//                 {loadingOlder ? (
//                   <Loader2 className="mr-2 h-4 w-4 animate-spin" />
//                 ) : (
//                   <ChevronUp className="mr-2 h-4 w-4" />
//                 )}
//                 Load older messages
//               </Button>
//             </div>
//           )}
//           {!messages.length && !loadingHistory && (
//             <div className="mx-auto flex max-w-md flex-col items-center pt-8 text-center">
//               <span className="grid h-12 w-12 place-items-center rounded-2xl bg-ai-soft text-ai">
//                 <FileSearch className="h-6 w-6" />
//               </span>
//               <h2 className="mt-3 text-lg font-semibold">
//                 Ask about your company knowledge
//               </h2>
//               <p className="mt-1 text-sm text-muted-foreground">
//                 Answers use indexed documents and show the evidence retrieved
//                 for each response.
//               </p>
//               <div className="mt-5 flex w-full flex-col gap-2">
//                 {suggestions.map((suggestion) => (
//                   <button
//                     type="button"
//                     key={suggestion}
//                     onClick={() => void ask(suggestion)}
//                     disabled={!!phase}
//                     className="rounded-xl border px-4 py-2.5 text-left text-sm hover:border-primary hover:bg-info-soft disabled:opacity-50"
//                   >
//                     {suggestion}
//                   </button>
//                 ))}
//               </div>
//             </div>
//           )}
//           {messages
//             .filter((message) => !isRedundantToolStatusMessage(message))
//             .map((message) => (
//               <React.Fragment key={message.id}>
//                 <div
//                   className={cn(
//                     "flex gap-3",
//                     message.role === "user" && "justify-end",
//                   )}
//                 >
//                   {message.role === "assistant" && (
//                     <span
//                       aria-label="AI assistant"
//                       title="AI assistant"
//                       className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary text-primary-foreground shadow-sm"
//                     >
//                       <Bot className="h-5 w-5" />
//                     </span>
//                   )}
//                   <div
//                     onContextMenu={(event) => showMessageMenu(event, message)}
//                     onTouchStart={() => {
//                       clearLongPress();
//                       longPressTimer.current = window.setTimeout(() => {
//                         setMessageMenu({
//                           x: 18,
//                           y: Math.max(12, window.innerHeight - 100),
//                           text: message.text,
//                         });
//                       }, 550);
//                     }}
//                     onTouchEnd={clearLongPress}
//                     onTouchMove={clearLongPress}
//                     className={cn(
//                       "max-w-[88%] min-w-0",
//                       message.role === "assistant" &&
//                         "rounded-2xl rounded-tl-md border border-border bg-card px-4 py-3.5 shadow-sm",
//                       message.role === "user" &&
//                         "rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-primary-foreground shadow-sm",
//                     )}
//                   >
//                     {message.role === "assistant" && (
//                       <p className="mb-1.5 text-[11px] font-semibold tracking-wide text-primary">
//                         Workspace Assistant
//                       </p>
//                     )}
//                     {message.files?.length ? (
//                       <div className="mb-2 flex flex-wrap gap-2">
//                         {message.files.map((file) => (
//                           <div
//                             key={file.id}
//                             className={cn(
//                               "flex max-w-full items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs",
//                               message.role === "user"
//                                 ? "border-primary-foreground/25 bg-primary-foreground/10 text-primary-foreground"
//                                 : "border-border bg-muted/60 text-foreground",
//                             )}
//                           >
//                             <FileText className="h-3.5 w-3.5 shrink-0" />
//                             <span className="max-w-52 truncate">
//                               {file.original_filename}
//                             </span>
//                             <span className="opacity-70">
//                               {file.ingestion_status}
//                             </span>
//                           </div>
//                         ))}
//                       </div>
//                     ) : null}
//                     {message.error ? (
//                       <div
//                         role="alert"
//                         className="flex items-center gap-2 rounded-xl bg-danger-soft px-3 py-2 text-sm text-danger"
//                       >
//                         <TriangleAlert className="h-4 w-4 shrink-0" />
//                         {message.text}
//                       </div>
//                     ) : (
//                       <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">
//                         {renderMessageContent(message.text)}
//                       </p>
//                     )}
//                     {message.role === "user" && message.toolSelection && (
//                       <div className="mt-2 flex flex-wrap gap-1.5">
//                         <Badge
//                           variant="secondary"
//                           className="bg-primary-foreground/15 text-current"
//                         >
//                           {friendlyActionName(
//                             message.toolSelection.action_name,
//                           )}
//                         </Badge>
//                       </div>
//                     )}
//                   </div>
//                   {message.role === "user" && (
//                     <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-surface text-[10px] font-semibold text-primary">
//                       {currentUser.initials}
//                     </span>
//                   )}
//                 </div>
//                 {message.role === "user" &&
//                   pendingActions
//                     .filter((action) => action.origin_message_id === message.id)
//                     .map((action) => {
//                       const isPending = action.status === "pending_approval";
//                       const isBusy = actionBusy === action.id;
//                       const statusLabel: Record<string, string> = {
//                         pending_approval: "Awaiting approval",
//                         approved: "Approved",
//                         executing: "Executing",
//                         executed: "Executed",
//                         denied: "Cancelled",
//                         failed: "Failed",
//                         expired: "Expired",
//                       };

//                       return (
//                         <div
//                           key={`approval-${action.id}`}
//                           className="flex items-start gap-3"
//                         >
//                           <span
//                             aria-label="AI assistant"
//                             title="AI assistant"
//                             className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary text-primary-foreground shadow-sm"
//                           >
//                             <Bot className="h-5 w-5" />
//                           </span>
//                           <div className="max-w-[88%] min-w-0 rounded-2xl rounded-tl-md border border-border bg-card px-4 py-3.5 text-foreground shadow-sm">
//                             <p className="mb-1.5 text-[11px] font-semibold tracking-wide text-primary">
//                               Workspace Assistant
//                             </p>
//                             <div className="rounded-xl border border-border bg-background/80 p-3 shadow-sm">
//                               <div className="flex items-center justify-between gap-2">
//                                 <span className="text-xs font-semibold">
//                                   {friendlyProviderName(action.provider)} ·{" "}
//                                   {friendlyActionName(action.tool_name)}
//                                 </span>
//                                 <Badge
//                                   variant={
//                                     action.status === "executed"
//                                       ? "default"
//                                       : isPending
//                                         ? "outline"
//                                         : "secondary"
//                                   }
//                                 >
//                                   {statusLabel[action.status] || action.status}
//                                 </Badge>
//                               </div>
//                               {isPending && (
//                                 <>
//                                   <p className="mt-2 text-sm">
//                                     This action requires your approval before it
//                                     can make changes.
//                                   </p>
//                                   <div className="mt-3 flex gap-2">
//                                     <Button
//                                       size="sm"
//                                       disabled={!!actionBusy}
//                                       onClick={() =>
//                                         void decideAction(action, "approve")
//                                       }
//                                     >
//                                       {isBusy ? (
//                                         <Loader2 className="mr-1 h-4 w-4 animate-spin" />
//                                       ) : (
//                                         <Check className="mr-1 h-4 w-4" />
//                                       )}
//                                       Approve
//                                     </Button>
//                                     <Button
//                                       size="sm"
//                                       variant="outline"
//                                       disabled={!!actionBusy}
//                                       onClick={() =>
//                                         void decideAction(action, "deny")
//                                       }
//                                     >
//                                       <X className="mr-1 h-4 w-4" /> Cancel
//                                     </Button>
//                                   </div>
//                                 </>
//                               )}
//                               {action.status === "executed" && (
//                                 <p className="mt-2 text-xs text-muted-foreground">
//                                   {actionOutcomeText(action)}
//                                 </p>
//                               )}
//                               {action.status === "failed" && (
//                                 <p className="mt-2 text-xs text-destructive">
//                                   The action could not be completed. Check the
//                                   connection and try again.
//                                 </p>
//                               )}
//                               {action.status === "denied" && (
//                                 <p className="mt-2 text-xs text-muted-foreground">
//                                   You cancelled this action. No external change
//                                   was made.
//                                 </p>
//                               )}
//                             </div>
//                           </div>
//                         </div>
//                       );
//                     })}
//               </React.Fragment>
//             ))}

//           {phase && (
//             <div className="flex items-start gap-3" aria-live="polite">
//               <span
//                 aria-label="AI assistant processing"
//                 className="grid h-9 w-9 shrink-0 place-items-center rounded-xl border border-primary/20 bg-primary text-primary-foreground shadow-sm"
//               >
//                 <Bot className="h-5 w-5" />
//               </span>
//               <div className="min-w-0">
//                 <p className="text-sm font-medium">
//                   {phase === "queued"
//                     ? "Waiting for an available agent…"
//                     : phaseLabels[phaseIndex]}
//                 </p>
//                 <div className="mt-2 flex items-center gap-1.5">
//                   {phaseLabels.map((label, index) => (
//                     <span
//                       key={label}
//                       title={label}
//                       className={cn(
//                         "h-1.5 flex-1 rounded-full",
//                         index <= phaseIndex ? "bg-primary" : "bg-muted",
//                       )}
//                     />
//                   ))}
//                 </div>
//                 <p className="mt-1 text-xs text-muted-foreground">
//                   This may take a few moments. Your response will appear here
//                   automatically.
//                 </p>
//               </div>
//             </div>
//           )}
//           <div ref={endRef} />
//         </div>
//         <form
//           onSubmit={(event) => {
//             event.preventDefault();
//             void ask(input);
//           }}
//           className="border-t p-3"
//         >
//           <div className="rounded-2xl border border-slate-300 bg-white p-2.5 shadow-[0_4px_18px_rgba(15,23,42,0.08)] transition-all dark:border-slate-700 dark:bg-slate-950 focus-within:border-violet-500 focus-within:ring-[3px] focus-within:ring-violet-500/20">
//             {(selectedTool || selectedAction) && (
//               <div className="mb-2 flex flex-wrap items-center gap-2 px-1 pt-1">
//                 {selectedTool && (
//                   <Badge
//                     variant="outline"
//                     className="gap-1.5 rounded-lg border border-violet-300 bg-violet-100 px-2.5 py-1 font-semibold text-violet-900 shadow-sm dark:border-violet-700 dark:bg-violet-950/70 dark:text-violet-200"
//                   >
//                     <PlugZap className="h-3 w-3" />
//                     {friendlyProviderName(selectedTool.provider)}
//                     <button
//                       type="button"
//                       aria-label="Remove selected tool"
//                       onClick={() => {
//                         setSelectedTool(null);
//                         setSelectedAction(null);
//                       }}
//                       className="ml-1 rounded-full hover:bg-muted"
//                     >
//                       <X className="h-3 w-3" />
//                     </button>
//                   </Badge>
//                 )}
//                 {selectedAction && (
//                   <Badge
//                     variant="outline"
//                     className="gap-1.5 rounded-lg border border-sky-300 bg-sky-50 px-2.5 py-1 font-semibold text-sky-900 shadow-sm dark:border-sky-700 dark:bg-sky-950/60 dark:text-sky-200"
//                   >
//                     {selectedAction.label ||
//                       friendlyActionName(selectedAction.name)}
//                     <button
//                       type="button"
//                       aria-label="Remove selected operation"
//                       onClick={() => setSelectedAction(null)}
//                       className="ml-1 rounded-full hover:bg-muted"
//                     >
//                       <X className="h-3 w-3" />
//                     </button>
//                   </Badge>
//                 )}
//               </div>
//             )}
//             {selectedFiles.length > 0 && (
//               <div className="mb-2 flex flex-wrap gap-2 px-1 pt-1">
//                 {selectedFiles.map((file, index) => (
//                   <Badge
//                     key={`${file.name}-${file.lastModified}-${index}`}
//                     variant="outline"
//                     className="gap-1.5 border-slate-300 bg-slate-100 px-2 py-1 text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
//                   >
//                     <FileText className="h-3 w-3" />
//                     <span className="max-w-40 truncate">{file.name}</span>
//                     <button
//                       type="button"
//                       aria-label={`Remove ${file.name}`}
//                       onClick={() =>
//                         setSelectedFiles((current) =>
//                           current.filter((_, fileIndex) => fileIndex !== index),
//                         )
//                       }
//                       className="rounded-full hover:bg-muted"
//                     >
//                       <X className="h-3 w-3" />
//                     </button>
//                   </Badge>
//                 ))}
//               </div>
//             )}
//             <input
//               ref={fileInputRef}
//               type="file"
//               multiple
//               accept=".pdf,.csv,.txt,.xlsx,.xls,.docx,.png,.jpg,.jpeg,.webp"
//               className="hidden"
//               onChange={(event) => {
//                 const incoming = Array.from(event.target.files ?? []);
//                 setSelectedFiles((current) =>
//                   [...current, ...incoming].slice(0, 10),
//                 );
//                 event.target.value = "";
//               }}
//             />
//             <textarea
//               ref={inputRef}
//               value={input}
//               onChange={(event) => {
//                 setInput(event.target.value);
//                 const element = event.currentTarget;
//                 element.style.height = "auto";
//                 element.style.height = `${Math.min(element.scrollHeight, 280)}px`;
//                 element.style.overflowY =
//                   element.scrollHeight > 280 ? "auto" : "hidden";
//               }}
//               onInput={(event) => {
//                 const element = event.currentTarget;
//                 element.style.height = "auto";
//                 element.style.height = `${Math.min(element.scrollHeight, 280)}px`;
//                 element.style.overflowY =
//                   element.scrollHeight > 280 ? "auto" : "hidden";
//               }}
//               onKeyDown={(event) => {
//                 if (
//                   event.key === "Enter" &&
//                   !event.shiftKey &&
//                   !event.nativeEvent.isComposing
//                 ) {
//                   event.preventDefault();
//                   void ask(input);
//                 }
//               }}
//               rows={1}
//               maxLength={10000}
//               placeholder="Message your workspace assistant…"
//               aria-label="Message"
//               className="block max-h-[280px] min-h-12 w-full resize-y overflow-y-auto rounded-lg bg-transparent px-3 py-2.5 text-[14px] leading-6 text-slate-900 outline-none placeholder:text-slate-500 dark:text-slate-100 dark:placeholder:text-slate-400"
//               disabled={!!phase}
//             />
//             <div className="mt-2 flex items-center justify-between gap-2 border-t border-slate-200 pt-2.5 dark:border-slate-800">
//               <div className="flex min-w-0 items-center gap-2">
//                 <Button
//                   type="button"
//                   size="sm"
//                   variant="outline"
//                   className="h-9 rounded-xl"
//                   disabled={!!phase || selectedFiles.length >= 10}
//                   onClick={() => fileInputRef.current?.click()}
//                   aria-label="Attach files to conversation"
//                   title="Attach files"
//                 >
//                   <Paperclip className="h-4 w-4" />
//                 </Button>
//                 <Popover open={toolsOpen} onOpenChange={setToolsOpen}>
//                   <PopoverTrigger asChild>
//                     <Button
//                       type="button"
//                       size="sm"
//                       variant="outline"
//                       className="h-9 rounded-xl border-slate-300 bg-slate-50 px-3 text-xs font-semibold text-slate-800 shadow-sm hover:border-violet-400 hover:bg-violet-50 hover:text-violet-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-violet-950/50"
//                     >
//                       <Wrench className="mr-1.5 h-3.5 w-3.5" />
//                       {selectedTool
//                         ? friendlyProviderName(selectedTool.provider)
//                         : "Select a tool"}
//                       <ChevronDownIcon className="ml-1.5 h-3.5 w-3.5 opacity-60" />
//                     </Button>
//                   </PopoverTrigger>
//                   <PopoverContent
//                     align="start"
//                     side="top"
//                     className="w-[min(340px,calc(100vw-2rem))] rounded-2xl border bg-popover p-2 shadow-xl"
//                   >
//                     <div className="px-2 py-1.5">
//                       <p className="text-sm font-semibold">
//                         Choose a connected tool
//                       </p>
//                       <p className="mt-0.5 text-xs text-muted-foreground">
//                         Only active general-purpose connections are shown.
//                       </p>
//                     </div>
//                     <div className="max-h-64 space-y-1 overflow-y-auto">
//                       {toolsLoading ? (
//                         <div className="flex items-center gap-2 px-2 py-4 text-xs text-muted-foreground">
//                           <Loader2 className="h-4 w-4 animate-spin" />
//                           Checking connected tools…
//                         </div>
//                       ) : availableTools.length ? (
//                         availableTools.map((tool) => (
//                           <button
//                             key={tool.id}
//                             type="button"
//                             onClick={() => {
//                               setSelectedTool(tool);
//                               setToolsOpen(false);
//                             }}
//                             className={cn(
//                               "flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm transition-colors hover:bg-accent",
//                               selectedTool?.id === tool.id && "bg-accent",
//                             )}
//                           >
//                             <span className="flex min-w-0 items-center gap-2.5">
//                               <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border bg-background">
//                                 <PlugZap className="h-4 w-4 text-primary" />
//                               </span>
//                               <span className="min-w-0">
//                                 <span className="block font-medium">
//                                   {friendlyProviderName(tool.provider)}
//                                 </span>
//                                 <span className="block text-xs text-muted-foreground">
//                                   {tool.display_name}
//                                 </span>
//                               </span>
//                             </span>
//                             <Badge variant="secondary" className="ml-2">
//                               Connected
//                             </Badge>
//                           </button>
//                         ))
//                       ) : (
//                         <div className="px-3 py-5 text-center">
//                           <PlugZap className="mx-auto h-5 w-5 text-muted-foreground" />
//                           <p className="mt-2 text-sm font-medium">
//                             No connected tools
//                           </p>
//                           <p className="mt-1 text-xs text-muted-foreground">
//                             Connect an integration from the Connections page.
//                           </p>
//                           <Link
//                             href="/connections"
//                             onClick={() => setToolsOpen(false)}
//                             className="mt-3 inline-block text-xs font-medium text-primary hover:underline"
//                           >
//                             Manage connections
//                           </Link>
//                         </div>
//                       )}
//                     </div>
//                   </PopoverContent>
//                 </Popover>
//                 {selectedTool && (
//                   <Popover>
//                     <PopoverTrigger asChild>
//                       <Button
//                         type="button"
//                         size="sm"
//                         variant="ghost"
//                         className="h-9 max-w-[210px] rounded-xl border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-800 shadow-sm hover:border-sky-400 hover:bg-sky-50 hover:text-sky-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-sky-950/50"
//                       >
//                         <Search className="mr-1.5 h-3.5 w-3.5" />
//                         <span className="truncate">
//                           {selectedAction
//                             ? selectedAction.label ||
//                               friendlyActionName(selectedAction.name)
//                             : "Choose operation"}
//                         </span>
//                         <ChevronDownIcon className="ml-1 h-3 w-3 shrink-0" />
//                       </Button>
//                     </PopoverTrigger>
//                     <PopoverContent
//                       align="start"
//                       side="top"
//                       className="w-[min(340px,calc(100vw-2rem))] rounded-2xl border bg-popover p-2 shadow-xl"
//                     >
//                       <div className="px-2 py-1.5">
//                         <p className="text-sm font-semibold">
//                           Choose an action
//                         </p>
//                         <p className="mt-0.5 text-xs text-muted-foreground">
//                           Available actions for{" "}
//                           {friendlyProviderName(selectedTool.provider)}.
//                         </p>
//                       </div>
//                       {actionsLoading ? (
//                         <div className="flex items-center gap-2 px-2 py-4 text-xs text-muted-foreground">
//                           <Loader2 className="h-4 w-4 animate-spin" />
//                           Loading available operations…
//                         </div>
//                       ) : availableActions.length ? (
//                         <div className="max-h-64 space-y-1 overflow-y-auto">
//                           {availableActions.map((action) => (
//                             <button
//                               key={action.name}
//                               type="button"
//                               onClick={() => setSelectedAction(action)}
//                               className={cn(
//                                 "w-full rounded-xl px-3 py-2.5 text-left hover:bg-accent",
//                                 selectedAction?.name === action.name &&
//                                   "bg-accent",
//                               )}
//                             >
//                               <span className="block text-sm font-medium">
//                                 {action.label ||
//                                   friendlyActionName(action.name)}
//                               </span>
//                               {action.description && (
//                                 <span className="mt-0.5 line-clamp-2 block text-xs text-muted-foreground">
//                                   {action.description}
//                                 </span>
//                               )}
//                             </button>
//                           ))}
//                         </div>
//                       ) : (
//                         <p className="px-3 py-4 text-xs leading-5 text-muted-foreground">
//                           The backend currently exposes write-action discovery
//                           for this integration. Read operations and a complete
//                           friendly action catalog are not available through an
//                           API yet.
//                         </p>
//                       )}
//                     </PopoverContent>
//                   </Popover>
//                 )}
//               </div>
//               <Button
//                 type="submit"
//                 size="icon"
//                 aria-label="Send"
//                 className="h-9 w-9 shrink-0 rounded-xl bg-violet-600 text-white shadow-sm hover:bg-violet-700"
//                 disabled={!input.trim() || !!phase}
//               >
//                 <SendHorizontal className="h-4 w-4" />
//               </Button>
//             </div>
//           </div>
//           <p className="mt-2 px-1 text-[11px] text-muted-foreground">
//             Enter to send · Shift+Enter for a new line · Drag the composer edge
//             to resize
//           </p>
//         </form>
//       </section>

//       <aside className="hidden min-h-0 flex-col rounded-2xl border bg-card shadow-card lg:flex">
//         <header className="border-b px-4 py-3.5">
//           <div className="flex items-center justify-between gap-2">
//             <div className="min-w-0">
//               <h2 className="text-sm font-semibold">Cited sources</h2>
//               <p className="text-xs text-muted-foreground">
//                 References from the selected answer
//               </p>
//             </div>
//             <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] text-muted-foreground">
//               {activeSources.length}
//             </span>
//           </div>
//         </header>
//         <div className="min-h-0 flex-1 overflow-y-auto p-4">
//           <SourceList
//             sources={activeSources}
//             emptyText="Select an answer with citations to inspect its supporting evidence."
//           />
//         </div>
//       </aside>

//       {messageMenu && (
//         <>
//           <button
//             type="button"
//             aria-label="Close message actions"
//             className="fixed inset-0 z-[60] cursor-default"
//             onClick={() => setMessageMenu(null)}
//           />
//           <div
//             style={{ left: messageMenu.x, top: messageMenu.y }}
//             className="fixed z-[61] min-w-44 rounded-lg border bg-card p-1 shadow-xl"
//           >
//             <button
//               type="button"
//               onClick={() => void copyMessage(messageMenu.text)}
//               className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-sm hover:bg-muted"
//             >
//               <Copy className="h-4 w-4" /> Copy message
//             </button>
//           </div>
//         </>
//       )}

//       {conversationPendingDelete && (
//         <div
//           className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
//           onMouseDown={(event) => {
//             if (event.target === event.currentTarget && !conversationActionBusy)
//               setConversationPendingDelete(null);
//           }}
//         >
//           <div
//             role="alertdialog"
//             aria-modal="true"
//             aria-labelledby="delete-conversation-title"
//             aria-describedby="delete-conversation-description"
//             className="w-full max-w-md rounded-xl border bg-card p-5 shadow-2xl"
//           >
//             <div className="flex items-start gap-3">
//               <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-danger-soft text-danger">
//                 <Trash2 className="h-5 w-5" />
//               </span>
//               <div className="min-w-0 flex-1">
//                 <h2
//                   id="delete-conversation-title"
//                   className="text-base font-semibold"
//                 >
//                   Delete conversation?
//                 </h2>
//                 <p
//                   id="delete-conversation-description"
//                   className="mt-1 text-sm text-muted-foreground"
//                 >
//                   This will permanently delete{" "}
//                   <strong className="break-words text-foreground">
//                     {conversationPendingDelete.title || "New chat"}
//                   </strong>{" "}
//                   and all its messages. This action cannot be undone.
//                 </p>
//               </div>
//               <button
//                 type="button"
//                 aria-label="Close dialog"
//                 disabled={!!conversationActionBusy}
//                 onClick={() => setConversationPendingDelete(null)}
//                 className="rounded-md p-1 text-muted-foreground hover:bg-muted disabled:opacity-50"
//               >
//                 <X className="h-4 w-4" />
//               </button>
//             </div>
//             <div className="mt-6 flex justify-end gap-2">
//               <Button
//                 type="button"
//                 variant="outline"
//                 disabled={!!conversationActionBusy}
//                 onClick={() => setConversationPendingDelete(null)}
//               >
//                 Cancel
//               </Button>
//               <Button
//                 type="button"
//                 variant="destructive"
//                 disabled={!!conversationActionBusy}
//                 onClick={() => void deleteConversation()}
//               >
//                 {conversationActionBusy === conversationPendingDelete.id ? (
//                   <>
//                     <Loader2 className="mr-2 h-4 w-4 animate-spin" />
//                     Deleting…
//                   </>
//                 ) : (
//                   <>
//                     <Trash2 className="mr-2 h-4 w-4" />
//                     Delete conversation
//                   </>
//                 )}
//               </Button>
//             </div>
//           </div>
//         </div>
//       )}
//     </div>
//   );
// }
