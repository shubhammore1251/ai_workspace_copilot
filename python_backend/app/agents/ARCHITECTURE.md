# Agent execution boundaries

## Active ticket workflows

- **Ticket ingestion / support resolution:** the existing support-resolution LangGraph workflow remains active for email and webhook ticket ingestion. It retrieves operational data and knowledge, processes evidence, builds context, generates a draft, and evaluates the result.
- **Ticket Intelligence conversation:** `awc.process_ticket_chat_execution` is the conversational worker. It loads ticket facts, persisted ticket intelligence, conversation history, workspace documents, and ticket-conversation attachments. It does not invoke the Global Chat supervisor for ordinary questions.
- **Tools Agent:** invoked only when a user explicitly selects a connected account and action in Ticket Intelligence. Read operations execute through the existing Composio tool service. Mutating actions are persisted as pending approvals and are not executed by the chat worker.
- **Web search:** exposed as an optional capability in the ticket worker for explicit public/current-information requests. It supplements internal ticket and workspace evidence; it does not replace it.

## Retained but not used by Ticket Intelligence

- `supervisor/graph.py` is retained for the legacy Global Chat flow. Its route is not registered in the workspace navigation or API conversation router while Ticket Intelligence is the primary chat surface.
- Global Chat conversation models, services, components, and page source are retained for potential reuse. They are not deleted.
