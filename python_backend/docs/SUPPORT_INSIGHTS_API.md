# Support Insights API

All routes are authenticated with the existing session-cookie authentication.

## Generation and delivery architecture

Celery Beat periodically discovers users with recent support tickets and queues stale or missing insight snapshots. A Celery worker performs the structured LLM analysis and persists the latest successful result in `insight_snapshots`.

The Insights page reads the persisted snapshot through the overview endpoint. Loading, refreshing, or changing the reporting period does not invoke the LLM. The AI analysis uses a canonical rolling 30-day window; the selected 7/30/90-day period controls deterministic charts and metrics.

`INSIGHTS_ANALYSIS_VERSION` is included in the snapshot fingerprint. Increment it when the prompt or output contract changes so the next scheduled scan regenerates snapshots even when ticket data has not changed.

## `GET /api/v1/insights/overview?period_days=30`

Supported periods: `7`, `30`, `90`.

Returns deterministic metrics derived from the authenticated user's support tickets:

- `metrics`: ticket volume, change versus the preceding equal-length period, resolution rate, resolution-rate change in percentage points, average resolution time, and current open/review/escalated backlog.
- `ticket_volume`: daily incoming ticket counts.
- `resolution_distribution`: status distribution for tickets created in the selected period.
- `human_review_outcomes`: accept/edit/reject/escalate decisions recorded in the period.
- `categories` and `priorities`: ticket distributions.
- `category_trends`: daily or weekly category movement.
- `data_quality`: record count and resolution-time availability.
- `ai_insights`: status and latest persisted AI snapshot.

Average resolution time is calculated only for tickets with a persisted `resolved_at` timestamp. Historical tickets are not backfilled because their true resolution time cannot be inferred from `updated_at`.

## AI snapshot contract (schema version 2.1)

A successful `ai_insights.result` contains:

- `executive_summary`: concise management briefing grounded in deterministic metrics.
- `business_insights`: concise plain-language findings with up to three human-readable `key_points`, a short business implication, and verified evidence.
- `recommendations`: concise actions with up to three ordered `action_steps`, a short rationale, `expected_outcome`, and verified evidence.
- `recurring_issues`: optional repeated ticket themes that do not duplicate trend analysis.
- `generated_at`, `period_days`, `model`, and `schema_version`.

Evidence includes the verified ticket ID and readable ticket fields (`subject`, `category`, `priority`, `status`, and `created_at`). The API filters model-returned IDs against the authenticated user's supplied ticket evidence before attaching ticket records. The frontend links using the ticket ID but displays the human-readable subject and ticket metadata.

Findings without verified evidence are omitted. The model is instructed not to invent counts, trend direction, causes, ticket details, or expected outcomes.

## `POST /api/v1/insights/generate?period_days=30`

CSRF-protected and retained for compatibility. It returns the current cached snapshot only. Celery Beat owns refresh scheduling; this endpoint does not invoke the LLM or enqueue generation.

If the OpenAI API key is not configured, the snapshot reports `status: unavailable`. If generation fails, the snapshot reports `status: failed`; a previously successful result is retained when one exists.

## Resolution timestamp

The `resolved_at` column is set when an operator marks a ticket resolved. It is cleared if the ticket is reopened, edited, approved for manual sending, or escalated. Existing historical tickets remain `NULL` unless their actual resolution timestamp is known.
