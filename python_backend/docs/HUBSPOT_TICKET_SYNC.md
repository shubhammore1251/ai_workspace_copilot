# HubSpot Inbox ticket import

## Endpoint

```http
POST /api/v1/tickets/sync/hubspot?limit=100
```

Optional query parameters:

- `connection_id`: required when the authenticated user has multiple connected HubSpot accounts.
- `limit`: number of tickets to process in this request, from 1 to 500 (default 100).
- `after`: cursor returned by the previous response, when the selected Composio action supports cursor pagination.

The endpoint is authenticated and CSRF-protected. It uses the user's persisted
HubSpot `ConnectorConnection` and the central integration/action catalog. It
only executes one of the approved read actions: `HUBSPOT_LIST_TICKETS`,
`HUBSPOT_SEARCH_TICKETS`, or `HUBSPOT_GET_TICKETS`.

The service reads the Composio action schema and sends only recognized argument
names. It refuses unknown required arguments and does not guess arbitrary
provider parameters. If no compatible list action is available, the endpoint
returns a clear provider configuration error.

## Import behaviour

- HubSpot ticket IDs are stored in `IntegrationEvent` using the `hubspot` source,
  providing user-scoped idempotency.
- Imported `SupportTicket.source` is `hubspot`.
- `SupportTicket.source_metadata` stores `provider`, `external_ticket_id`, and
  `sync_status`.
- The existing external ticket ingestion pipeline performs classification,
  duplicate detection, workflow dispatch, and automation event dispatch.
- Repeated imports of an already-created external ticket are skipped rather
  than creating a second internal ticket.
- Records without an ID or subject are skipped.
- Customer email is populated only if the ticket payload includes an email
  property. This version does not make separate contact-association requests.
- This phase imports new tickets; it does not reconcile later HubSpot edits or
  write internal changes back to HubSpot.

## Response

The response includes `fetched`, `imported`, `skipped`, `failed`, `has_more`,
`next_cursor`, and a bounded list of errors. The Inbox UI retains the cursor in
page state and offers a next-batch action while the current page remains open.

## Verification

Unit tests cover payload normalization, missing required ticket fields,
response pagination extraction, schema-aware argument construction, and
fail-closed handling of unknown required action arguments. Live Composio action
schemas and HubSpot portal data still require an authenticated integration test.
