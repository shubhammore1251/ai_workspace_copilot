# Native automations

Native automation rules are user-scoped and use existing general-purpose Composio connections. Support-inbound mailbox connections are intentionally excluded from automation writes.

## Supported triggers

- `ticket_created`: after a ticket is persisted, including tickets ingested from a connected support inbox.
- `ticket_urgent`: when a ticket is created with urgent priority.
- `ticket_escalated`: when a ticket is explicitly escalated.
- `ticket_resolved`: when a ticket is explicitly resolved.

## Create a rule

Use `POST /api/v1/automations/rules` with a connected general-purpose connection, provider, exact Composio action name, and JSON arguments. The action must match the provider and be classified as a non-destructive write action by `app.tools.registry`.

Supported argument tokens are `{{ticket.id}}`, `{{ticket.subject}}`, `{{ticket.body}}`, `{{ticket.customer_email}}`, `{{ticket.priority}}`, `{{ticket.status}}`, and `{{ticket.category}}`.

## Execution

When a ticket event matches an enabled rule, the backend creates an
`AutomationExecution` record with status `queued` and dispatches
`awc.execute_automation` to Celery. The worker revalidates the rule, owned
connection, provider and write-action policy before calling Composio. It then
persists the result or error on the same execution record.

Matching automation rules execute automatically; they do not create chat
`PendingAction` records and do not require conversational approval. The
`PendingAction` workflow remains reserved for write actions requested directly
during a chat conversation.

Execution statuses are `queued`, `running`, `succeeded`, and `failed`.
Idempotency is enforced by the unique rule/ticket/event constraint.

## API

- `GET/POST /api/v1/automations/rules`\n- `GET /api/v1/automations/channels?connection_id=...` (Slack channel discovery; read-only)
- `PATCH/DELETE /api/v1/automations/rules/{rule_id}`
- `GET /api/v1/automations/executions`
- Existing workflow run endpoints remain available at `/api/v1/automations/runs`.

## Database

The `automation_rules.conditions` JSONB column is added to the existing rules table. Preview the development schema change before applying it. The automation tables are included in the metadata sync: `automation_rules` and `automation_executions`. Preview the development schema change before applying it:

```bash
python -m scripts.sync_dev_schema
python -m scripts.sync_dev_schema --apply
```


## Execution configuration

The legacy `execution_mode` field is retained for API compatibility, but
matching rules execute automatically. Approval settings do not route automation
runs through chat Pending Actions.
