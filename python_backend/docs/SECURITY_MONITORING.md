# Security Monitoring

Security incidents are recorded through `record_security_incident_best_effort`. The hook is called from the Ticket Chat guardrail decision path for blocked NeMo input rails and deterministic support-scope blocks. It uses an isolated database session and catches persistence errors; it must never alter the guardrail decision or the ticket execution lifecycle.

## Configuration

Set `ADMIN_EMAILS` to a comma-separated allowlist of administrator email addresses. Leave it empty to disable admin endpoints (deny all).

## Admin API

- `GET /api/v1/admin/security/incidents?limit=100&status=new`
- `PATCH /api/v1/admin/security/incidents/{incident_id}` with `{"status": "reviewing"}` (allowed: `new`, `reviewing`, `resolved`, `false_positive`)
- `GET /api/v1/admin/llm-usage?days=30`

All endpoints require an authenticated session and an email in `ADMIN_EMAILS`. Security incident excerpts are truncated and redact common secret formats. Incident fingerprints are deduplicated for 24 hours.

## Database

Apply the Alembic migration `a91c7e4d2b60` before deploying the updated backend.
\n\n## Administrator access\n\nConfigure `ADMIN_EMAILS` as a comma-separated bootstrap allowlist and set a unique random `ADMIN_MFA_ENCRYPTION_KEY` (at least 32 characters) in production. Admin accounts use TOTP MFA. Workspace APIs reject admin-role sessions; admin APIs require admin role and a recently verified MFA session.\n

## First administrator bootstrap

Configure `ADMIN_EMAILS` with the exact administrator email and `ADMIN_BOOTSTRAP_SECRET` with at least 32 random characters. Call `POST /api/v1/admin/bootstrap` once with the `X-Admin-Bootstrap-Secret` header and JSON body containing `full_name`, `email`, and a password of at least 12 characters. The email must be allowlisted. The endpoint creates an admin without a workspace, or promotes an existing allowlisted user without changing that user's password. It refuses to run if an admin already exists. Remove the bootstrap secret from the runtime environment after successful provisioning.
