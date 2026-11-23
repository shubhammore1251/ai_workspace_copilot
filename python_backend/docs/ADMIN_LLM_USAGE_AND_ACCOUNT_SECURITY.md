# Administrator LLM Usage and Account Security

## Database migration

Run the normal migration command after deploying the backend:

```bash
alembic upgrade head
```

This adds `users.admin_mfa_pending_secret`, which stores an encrypted staged authenticator secret while an administrator replaces an existing authenticator. The active MFA secret is not replaced until the new code is verified.

## LLM usage endpoints

All endpoints require an administrator session with recently verified MFA.

- `GET /api/v1/admin/llm-usage?days=30`: aggregate usage, daily trend, 12-month trend, and ticket-efficiency metrics.
- `GET /api/v1/admin/llm-usage/tickets?page=1&page_size=25&search=...`: paginated list of all tickets and their linked LLM usage. `days` is optional; omit it to include all tickets.
- `GET /api/v1/admin/llm-usage/tickets/{ticket_id}`: individual provider invocations for a ticket, including execution IDs and prompt component counts.

Ticket-level totals aggregate `llm_usage` rows by `ticket_id`. Calls are also associated with `execution_id` where the calling workflow has an execution. Records created before ticket association was instrumented may not be attributable to a ticket and are not retroactively guessed.

Provider-reported input/output/total token counts are authoritative when available. Prompt component counts are a tokenizer-based breakdown of message content and are marked approximate because provider-specific framing and hidden serialization overhead may not be represented. If the model tokenizer is unavailable, the breakdown is marked estimated.

## Administrator password reset while signed in

- `POST /api/v1/admin/account/password/request`: sends a password-reset OTP to the authenticated administrator's verified email.
- `POST /api/v1/admin/account/password/confirm`: accepts `{ "code": "123456", "new_password": "..." }`, consumes the OTP, updates the password, revokes all active sessions, and clears the session cookie. The administrator must sign in again and complete MFA.

Both endpoints require the authenticated admin session and CSRF protection. The current password is intentionally not required; email OTP verifies mailbox ownership.

## Authenticator replacement

- `POST /api/v1/admin/mfa/replace/setup`: requires a recently MFA-verified admin session and CSRF protection; returns a new QR code and manual key. It only stages the encrypted secret.
- `POST /api/v1/admin/mfa/replace/verify`: accepts `{ "code": "123456" }`; requires the existing verified admin session and CSRF protection. The staged secret becomes active only after successful verification.

The old authenticator remains valid until replacement succeeds. A staged secret is overwritten if setup is restarted.
