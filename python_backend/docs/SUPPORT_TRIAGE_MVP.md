# Support Triage & Resolution Copilot — backend MVP

## Workflow

1. An authenticated user submits a support ticket to `POST /api/v1/tickets`.
2. Deterministic triage assigns category, priority, missing information, routing recommendation, and recommended action. Security incidents and service outages receive urgent priority.
3. Recent open tickets from the same customer are compared using token-set Jaccard similarity. Potential duplicates are flagged for human confirmation; tickets are never automatically merged.
4. Customer ticket history is attached as continuity context only. Repeated contact must never reduce priority.
5. A user triggers `POST /api/v1/tickets/{ticket_id}/resolve`. A bounded LangGraph workflow prepares context, generates a response draft (or a safe fallback), and enforces a human-review gate.
6. The resolution record explicitly states that no knowledge-base evidence was retrieved by this workflow and that no external action was executed. Product-specific claims must be verified before sending.
7. A human records a decision via `POST /api/v1/tickets/{ticket_id}/review?decision=...` with `approve`, `edit`, `reject`, `escalate`, or `resolve`.

## Endpoints

- `POST /api/v1/tickets` — create and triage a ticket (requires session cookie, allowed Origin and CSRF validation).
- `GET /api/v1/tickets` — list the current user's tickets; optional `status`, `limit`, and `offset`.
- `GET /api/v1/tickets/{ticket_id}` — retrieve one ticket owned by the current user.
- `POST /api/v1/tickets/{ticket_id}/resolve` — run the Support Resolution LangGraph workflow and persist a human-reviewable draft. This does not send messages or execute external actions.
- `POST /api/v1/tickets/{ticket_id}/review?decision=...` — record the human decision.

## Agent graph

`prepare_context -> draft_response -> human_review_gate`

- `prepare_context`: normalizes ticket, triage, duplicate, and customer-history details and selects a bounded next action.
- `draft_response`: uses the configured OpenAI model for a customer-facing draft when appropriate; urgent and duplicate cases use conservative fallback drafts. If the model is unavailable, a safe fallback is returned.
- `human_review_gate`: records `pending_human_review`, `requires_human_review=true`, and `external_action_executed=false`.

The current ticket-resolution graph does **not** retrieve RAG/knowledge-base evidence. Its response explicitly records this limitation. The next integration step is to connect owner-scoped support knowledge retrieval and attach verifiable citations before claiming a knowledge-grounded resolution.

## Safety boundaries

- No draft is automatically sent to a customer.
- No Slack/Teams/email escalation is executed by this graph.
- A possible duplicate is not automatically merged.
- Customer history is context only and must not affect priority unfairly.
- The ticket endpoints enforce user ownership checks.

## Development schema sync

After changing SQLAlchemy tables, columns, relationships, indexes, or constraints, preview first:

```bash
python -m scripts.sync_dev_schema
```

Apply reviewed non-destructive changes:

```bash
python -m scripts.sync_dev_schema --apply
```

For intentionally approved destructive changes only:

```bash
python -m scripts.sync_dev_schema --apply --allow-destructive
```

See [`DB_SCHEMA_MIGRATION.md`](DB_SCHEMA_MIGRATION.md) for the full procedure.

## Verification status

Python syntax compilation was checked for this change. The review environment does not have `langchain_core` installed, so pytest collection stopped before tests could run. Run `pip install -e ".[dev]"` and `pytest -q` in the project's configured virtual environment, then perform an authenticated API smoke test against PostgreSQL and the configured model provider.
