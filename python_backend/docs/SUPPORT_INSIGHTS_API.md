# Support Insights API

All routes are authenticated with the existing session-cookie authentication.

## `GET /api/v1/insights/overview?period_days=30`

Supported periods: `7`, `30`, `90`.

Returns deterministic metrics derived from the authenticated user's support tickets:

- `metrics`: ticket volume, change versus the preceding equal-length period, resolution rate, resolution-rate change in percentage points, average resolution time, and current open/review/escalated backlog.
- `ticket_volume`: daily incoming ticket counts.
- `resolution_distribution`: status distribution for tickets created in the selected period.
- `human_review_outcomes`: accept/edit/reject/escalate decisions recorded in the period.
- `categories` and `priorities`: ticket distributions.
- `data_quality`: record count and resolution-time availability.

Average resolution time is calculated only for tickets with a persisted `resolved_at` timestamp. Historical tickets are not backfilled because their true resolution time cannot be inferred from `updated_at`.

## `POST /api/v1/insights/generate?period_days=30`

CSRF-protected. Makes one structured OpenAI call using the deterministic overview and up to 150 recent ticket evidence records. It returns:

- `executive_summary`
- `recurring_issues`
- `recommendations`
- verified `ticket_ids` and the matching ticket evidence records

The LLM cannot create ticket IDs: returned evidence IDs are filtered against the records supplied to the model. Findings without valid ticket evidence are omitted. No LangGraph workflow, agent orchestration, background task, or external action is used.

If the OpenAI API key is not configured, the endpoint returns `status: unavailable`. If generation fails, it returns `status: failed`; deterministic overview metrics remain available from the GET endpoint.

## Resolution timestamp

The `resolved_at` column is set when an operator marks a ticket resolved. It is cleared if the ticket is reopened, edited, approved for manual sending, or escalated. Existing historical tickets remain `NULL` unless their actual resolution timestamp is known.
