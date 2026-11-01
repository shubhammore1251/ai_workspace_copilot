# Support ticket email delivery

## Manual review

For an email-origin ticket, the reviewer clicks **Approve & Send**. The API records
approval first, then sends a reply using `GMAIL_REPLY_TO_THREAD` through the exact
Gmail `support_inbound` connection and original thread captured during ingestion.
The global Composio tool execution policy remains read-only for support inbox
connections; this dedicated service is the only narrowly scoped reply exception.

The support mailbox's Composio auth configuration must include Gmail send permission
(`https://www.googleapis.com/auth/gmail.send`) in addition to the scopes needed to
read the inbox. Reconnect the support mailbox after changing the auth configuration.
The code fails closed if the original connection, mailbox, customer address, or
Gmail thread ID is unavailable.

## Automatic replies

Automatic delivery is deliberately conservative. It currently requires all of:
- An email-origin ticket and customer email address.
- `how_to` category, low/normal priority, and triage confidence >= 0.85.
- No missing-information flags and no detected duplicate.
- Retrieved evidence from a company document whose filename indicates policy,
  support, FAQ, help, knowledge, or guide content.
- A successfully generated draft (not a fallback draft).
- No payment, refund, billing, transaction, fraud, cancellation, or other
  sensitive issue terms.

Everything else remains in human review. This is a narrow first policy, not a
claim that all low-priority tickets are safe for automation.

## Duplicate-send protection and uncertain outcomes

Before calling Gmail, the service commits `email_send_status=sending` while
holding a row lock. A second request sees `sending` and cannot send again. A
confirmed successful provider response changes the state to `sent`. A definitive
provider rejection is marked `failed` and retryable. A timeout or ambiguous
provider response is marked `unknown` and is not retryable automatically: check
the support mailbox's Sent folder before any manual reconciliation. This avoids
blind duplicate sends when Gmail may have accepted a message but the client did
not receive confirmation.

This is an application-level at-most-once safeguard, not a distributed exactly-once
guarantee across PostgreSQL and Gmail. Provider delivery must be verified for
production deployment.

## Escalation and resolution

Escalation continues to set ticket status to `escalated`; the inbox already exposes
an Escalated status filter. Resolution remains a separate explicit action and is
not inferred from sending a response.
