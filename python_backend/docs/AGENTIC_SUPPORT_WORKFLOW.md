# Agentic Support Workflow

## End-to-end flow

The support-resolution endpoint runs a bounded LangGraph workflow:

1. **Supervisor** — starts and records the support workflow.
2. **Triage Agent** — classifies the ticket, derives priority, detects urgency signals, and identifies missing information.
3. **Customer Context** — retrieves owner-scoped ticket history and checks for likely duplicates.
4. **Knowledge Agent** — searches completed, active workspace documents owned by the authenticated user, across that user's conversations. It records source metadata for evidence returned to the operator.
5. **Tools Agent** — runs only when the operator explicitly supplies `tool_query`; it uses connected tools and persists external write operations for approval instead of executing them immediately.
6. **Resolution Agent** — drafts a response grounded in ticket context and any retrieved evidence. It uses a safe fallback if the model is unavailable.
7. **Human Review Gate** — records the draft, evidence references, execution trace, and pending review state. No customer message is sent by this workflow.

The existing general chat Supervisor remains responsible for routing normal chat requests to the Knowledge Agent, Tools Agent, or general response. Support tickets use this dedicated supervisor-led subgraph because ticket processing has its own persisted ticket context and safety gates.

## Run a ticket through the complete workflow

Create a ticket:

```http
POST /api/v1/tickets
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: awc_session=<session-cookie>
```

Example body:

```json
{
  "customer_email": "customer@example.com",
  "subject": "Subscription payment failed",
  "body": "My subscription payment failed today. The dashboard shows an error after payment confirmation.",
  "source": "portal"
}
```

Copy the returned ticket ID, then generate the resolution:

```http
POST /api/v1/tickets/<ticket-id>/resolve
X-CSRF-Token: <csrf-token>
Cookie: awc_session=<session-cookie>
```

To explicitly ask the Tools Agent to prepare a connected-tool operation, pass an operator-provided query:

```http
POST /api/v1/tickets/<ticket-id>/resolve?tool_query=Search%20Gmail%20for%20the%20customer%20invoice
```

Only provide `tool_query` when the operator intentionally wants a connected-tool lookup/action. External write operations remain approval-gated by the existing Tools Agent.

Review the resulting `resolution` object in the ticket response. It includes `draft_response`, `recommended_action`, `evidence`, `customer_history`, `execution_trace`, `review_status`, and `external_action_executed`.

Then record a review decision using the existing review endpoint:

```http
POST /api/v1/tickets/<ticket-id>/review?decision=approve
X-CSRF-Token: <csrf-token>
Cookie: awc_session=<session-cookie>
```

Approval records that a human may manually send the draft; it does not send the message automatically.

## Safety and boundaries

- All ticket operations are scoped to the authenticated user's tickets.
- Knowledge retrieval uses only active, completed files belonging to that user.
- Ticket text and retrieved document content are treated as untrusted input.
- Tool calls are not inferred from ticket content. A tool query must be explicitly supplied by the operator.
- Tool write operations require the existing persisted approval workflow.
- The workflow never sends a customer response automatically.
- If there are no eligible documents, the workflow continues with an empty evidence list and explicitly notes that evidence was unavailable.
