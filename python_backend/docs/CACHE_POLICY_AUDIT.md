# Backend cache policy audit

## Implemented in this change

- Composio action metadata and input schemas are cached in Redis for 15 minutes.
- Cache key includes the app-owned connection ID, exact connected-account ID, and toolkit slug.
- Every action-catalog request still queries PostgreSQL for ownership, general-purpose connection, connected status, and connected-account ID before consulting Redis.
- Execution and approval paths continue to revalidate the persisted connection live. Cached metadata is never used as authorization.
- Reconnects naturally use a new connected-account ID and therefore a new cache key. A disconnected connection cannot reach the cached response because the live DB gate rejects it.
- Redis failures are fail-open: discovery falls back to Composio and the request continues.

## Route-by-route policy

| Area | Cache policy | Reason |
|---|---|---|
| Supported provider registry | Process/static metadata; safe to cache | Application-owned catalog changes only with deployments |
| Composio action names and schemas | Redis, 15 min (implemented) | Expensive/stable metadata; account-scoped key |
| Connection list and status | Live DB; Composio status checked when requested | Authorization and revocation must not be stale |
| Chat/conversation list and message history | Live DB | Frequently mutated, pagination-sensitive, and must reflect new messages immediately |
| Pending actions and execution status | Live DB | Approval, cancellation, idempotency and execution state are transactional |
| Tickets, inbox, ticket summaries | Live DB | Operational state and workflow transitions must be current |
| Knowledge-base file records and ingestion state | Live DB | Upload/delete/ingestion progress changes frequently |
| Dashboard and analytics aggregates | Live DB for now | Ticket changes affect counts; add short TTL only with event-driven invalidation and an agreed freshness target |
| File contents, downloads, signed storage access | Never cache authorization; storage response caching only if separately secured | Ownership and deletion state must be checked live |

## Deliberately not cached

This change does not cache user-specific mutable rows merely to reduce SQL reads. The current application has no centralized mutation event/invalidation layer for conversations, tickets, pending actions, files, and ingestion workers. Adding TTL-only caching there risks showing stale operational state. A later phase can introduce a shared cache invalidation service and per-user/per-resource keys before caching those routes.
