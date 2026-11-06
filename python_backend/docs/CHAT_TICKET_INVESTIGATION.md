# Chat ticket investigation

## Chat behavior

A chat message that explicitly references `ticket` or `case` followed by a UUID is resolved against `support_tickets` with both the ticket ID and authenticated user ID. A ticket owned by another user is indistinguishable from a missing ticket.

A matching ticket is passed through the existing main Supervisor graph with `workflow_type=support_ticket`, which invokes the existing support-resolution subgraph. The result is normalized into the ordinary chat response contract, including the resolution payload, evidence citations and execution trace.

Follow-up turns can reuse the ticket UUID from recent user messages in the same conversation. An explicit connected-integration write request takes precedence over the remembered ticket reference and includes recent assistant investigation output as context for the Tools Agent.

## Evidence

The support-resolution retrieval service searches workspace documents and, when a conversation ID is available, attachments from the current conversation. This allows the chat investigation to use workspace and conversation-level evidence together. Background ticket workflows without a conversation ID retain their prior fallback behavior.

## External actions

Connected integration write requests are routed to the Tools Agent. The Tools Agent may create a persisted pending action; it does not execute the write directly. The existing approval endpoint performs execution after approval.

## Current identifier limitation

Chat ticket lookup currently accepts UUID ticket IDs. It does not infer numeric/external ticket references. If the product displays a separate external ticket number, that needs a verified mapping to `support_tickets.source_metadata` before it can be supported safely.

## Verification

Python syntax compilation passed for all modified files. Pytest execution is blocked in the supplied runtime because `langgraph` is not installed. Run the new and existing tests in the configured backend environment:

```bash
pytest -q tests/test_chat_ticket_investigation.py tests/test_supervisor_support_ticket_entry.py tests/test_support_resolution_agent.py
```

## Investigation context and retrieval rules (2026-11-06 update)

Ticket investigation now constructs a compact context from explicit ticket fields and
allowlisted triage/resolution fields. It must not forward raw triage/resolution JSON,
retrieval ranking diagnostics, evidence manifests, chunk scores, token budgets, or
execution traces to the answer model.

PostgreSQL is the primary source for ticket facts. Knowledge retrieval is question-driven:
status/history/summary questions are answered from ticket data without a document search;
policy, refund, eligibility, evidence, SLA, or remedy questions trigger focused workspace
policy retrieval. The answer should explain how applicable policy evidence relates to the
specific ticket, cite only relevant claims inline, distinguish customer-reported facts from
verified operational facts, and remain concise and conversational.

This change reduces LLM context size and irrelevant citations. It does not yet migrate the
legacy `support_tickets.triage` and `support_tickets.resolution` JSONB columns into normalized
relational tables. Those columns remain in place for compatibility with existing ticket
creation, resolution, approval, delivery, and analytics paths. A separate backwards-compatible
schema migration and dual-read/write rollout is required before removing or changing them.