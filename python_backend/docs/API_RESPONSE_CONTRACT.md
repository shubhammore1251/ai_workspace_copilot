# API Response Contract

All JSON responses under `/api/v1` use the following envelope. The HTTP response status remains authoritative and is repeated in `status_code`.

```json
{
  "success": true,
  "data": {},
  "error": null,
  "meta": null,
  "status_code": 200
}
```

Successful responses place the resource itself in `data` (arrays remain arrays). Errors use `success: false`, `data: null`, and an `error` object containing `message` and, when available, `details`. `meta` is null unless metadata is available.

## Pagination

Paginated responses place the result array directly in `data` and pagination details in `meta.pagination`. Existing offset-paginated list endpoints expose `total`, `limit`, `offset`, and `has_more`.

### Conversation messages

`GET /api/v1/conversations/{conversation_id}/messages?limit=50` returns the newest page in chronological order. To fetch older messages, pass `before=<oldest-message-id-from-current-page>` with the same `limit`. The response uses: `meta.pagination.limit`, `has_more`, and `next_cursor`. Pass `next_cursor` as the next request's `before` value. The cursor is scoped to the requested conversation; an invalid or foreign cursor returns HTTP 400. New messages appended during pagination do not shift older pages.

## Authentication

Authentication remains database-backed session-cookie authentication. The `awc_session` cookie is HttpOnly. Login returns a CSRF token; after a page reload, an authenticated client can retrieve a fresh token from `GET /api/v1/auth/csrf`. Send `X-CSRF-Token` on state-changing requests. Safe methods do not require the CSRF header. Registration does not create a session; users must log in after registration.
