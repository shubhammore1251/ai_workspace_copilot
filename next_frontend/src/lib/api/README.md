# API infrastructure

Set `NEXT_PUBLIC_API_BASE_URL` to the FastAPI API root, including `/api/v1`.
See the repository `.env.example`.

- `client.ts`: shared Axios instance, credentials, CSRF request/response interceptors.
- `csrf.ts`: in-memory CSRF state and single-flight bootstrap from `GET /auth/csrf`.
- `request.ts`: typed request helpers and pagination extraction.
- `urls.ts`: URL constants mapped to routes registered in `app/api/routes.py`.
- `services/`: domain-specific API wrappers.

Request helpers unwrap the backend response envelope and return `data`.
`apiGetPaginated` returns `{ data, pagination }`.

Conversation history uses `limit` and `before`. The backend returns
`meta.pagination.next_cursor`; pass that value as `before` to fetch older
messages. Message pages are already returned in chronological order.

The `awc_session` cookie is HttpOnly and is never read by frontend JavaScript.
CSRF tokens are kept in memory. Failed requests are not automatically replayed
after a CSRF failure.
