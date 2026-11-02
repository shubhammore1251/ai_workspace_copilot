# Support ticket reply delivery

## Delivery routing

All customer-facing replies use `send_ticket_reply`, regardless of whether the
reply was generated automatically or approved by a human. The service selects
the delivery channel from the ticket's original intake source:

- **Gmail-fetched ticket (`source=email`)**: reply to the original Gmail thread
  using the same connected `support_inbound` mailbox and its captured thread ID.
- **API/webhook ticket (`source=webhook` or `source=api`)**: POST the final reply
  to the `callback_url` supplied when the ticket was created. The external system
  is responsible for applying the reply to its ticket and sending it to the customer.

The callback is optional when creating a ticket, preserving compatibility for
systems that only ingest tickets. Without a callback URL, an API/webhook ticket
can still be triaged and reviewed, but neither automatic delivery nor **Approve
& Send** can deliver a customer response. The API client must provide a callback
URL if it expects AWC to return replies.

## Automatic and human-approved paths

1. A ticket is ingested and the support-resolution workflow generates a draft.
2. The conservative gate permits automatic delivery only for low-risk,
   evidence-backed informational/policy questions with a configured delivery
   destination, sufficient triage confidence, no duplicate, and no unresolved
   customer-specific information requirement.
3. If eligible, the worker calls `send_ticket_reply(automatic=True)`.
4. Otherwise the ticket waits for human review. **Approve & Send** records the
   approval and calls `send_ticket_reply(automatic=False)` with the same draft
   (or human-edited draft).
5. The shared service routes the reply to Gmail or the API callback based on
   ticket source. It does not send webhook replies directly to `customer_email`.

## Callback contract

The ticket-ingestion request may include:

```json
{
  "external_ticket_id": "EXT-1024",
  "customer_email": "customer@example.com",
  "subject": "Refund policy question",
  "body": "Could you explain your refund policy?",
  "callback_url": "https://client.example.com/api/tickets/EXT-1024/reply"
}
```

AWC sends a JSON POST to that URL:

```json
{
  "external_ticket_id": "EXT-1024",
  "ticket_id": "<awc-ticket-uuid>",
  "customer_email": "customer@example.com",
  "subject": "Refund policy question",
  "response": "The concise customer-facing reply...",
  "status": "answered"
}
```

Headers include `Idempotency-Key: <awc-ticket-uuid>` and
`X-AWC-Event: ticket.reply`. The receiving system should persist the idempotency
key and apply each reply only once. The callback must use HTTPS and must not
resolve to localhost, private, or reserved IP addresses. Redirects are disabled.

## Duplicate-send protection and uncertain outcomes

Before the external side effect, AWC commits `email_send_status=sending` while
holding a ticket row lock. A confirmed success becomes `sent`; a definitive
provider rejection becomes `failed` and retryable. A timeout, network error, or
server-side 5xx is recorded as `unknown` and is not blindly retried because the
receiver may already have processed the reply. Reconcile the destination system
before retrying an unknown outcome. The callback receiver must honor the
idempotency header to protect against its own retries and duplicate events.

This is an application-level at-most-once safeguard, not a distributed
exactly-once guarantee across PostgreSQL and the external destination.

## Gmail permissions

The support mailbox's Composio auth configuration must include Gmail send
permission (`https://www.googleapis.com/auth/gmail.send`) in addition to inbox
read scopes. Reconnect the support mailbox after changing auth configuration.
The service fails closed if the original connection, mailbox, customer address,
or Gmail thread ID is unavailable.
