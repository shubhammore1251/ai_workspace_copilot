"""Safely exercise the Celery email-ingestion per-run cap with synthetic messages.

Run from python_backend:
    python -m scripts.test_email_ingestion_limit --user-id <USER_UUID> --count 30

Remove generated test tickets afterward:
    python -m scripts.test_email_ingestion_limit --cleanup <RUN_ID>

This does not send email or call Gmail/Composio. It feeds synthetic Gmail-shaped
messages into the real poll_support_mailboxes() worker loop, while replacing
only the provider fetch, mark-as-read, and ticket-persistence boundaries.
"""
from __future__ import annotations

import argparse
import logging
import uuid
from typing import Any

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.connector_connection import ConnectorConnection
from app.models.integration_credential import IntegrationEvent
from app.models.support_mailbox import SupportMailbox
from app.models.support_ticket import SupportTicket
from app.services.email_ingestion_worker import (
    MAX_BATCH_SIZE,
    poll_support_mailboxes,
)
from app.services.usage_limits import effective_limits

logger = logging.getLogger("awc.email_limit_test")


class ConnectionScopedSession:
    """Restrict the worker's mailbox query to this temporary test connection."""

    def __init__(self, session: Any, connection_id: uuid.UUID) -> None:
        self._session = session
        self._connection_id = connection_id

    def scalars(self, statement: Any) -> Any:
        return self._session.scalars(
            statement.where(ConnectorConnection.id == self._connection_id)
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._session, name)


def _make_messages(run_id: str, count: int) -> list[dict[str, Any]]:
    marker = f"AWC-EMAIL-LIMIT-TEST-{run_id}"
    return [
        {
            "id": f"{marker}_{index:03d}",
            "messageId": f"{marker}_{index:03d}",
            "subject": f"[{marker}] Synthetic support request {index:03d}",
            "messageText": (
                f"This is synthetic test message {index:03d}. "
                "I cannot access my account and need help restoring access."
            ),
            "sender": f"awc-limit-test-{index:03d}@example.invalid",
            "labelIds": ["INBOX", "CATEGORY_PRIMARY", "UNREAD"],
        }
        for index in range(1, count + 1)
    ]


def _cleanup_run(session: Any, run_id: str) -> int:
    marker = f"AWC-EMAIL-LIMIT-TEST-{run_id}"
    tickets = session.scalars(
        select(SupportTicket).where(
            SupportTicket.subject.like(f"[{marker}]%")
        )
    ).all()
    ticket_ids = [ticket.id for ticket in tickets]

    if ticket_ids:
        session.execute(
            delete(IntegrationEvent).where(
                IntegrationEvent.ticket_id.in_(ticket_ids)
            )
        )
        session.execute(
            delete(SupportTicket).where(SupportTicket.id.in_(ticket_ids))
        )

    # Also remove any leftover test connection/mailbox if a previous run
    # was interrupted before its temporary resources could be removed.
    connection_name = f"AWC Email Limit Test {run_id}"
    connections = session.scalars(
        select(ConnectorConnection).where(
            ConnectorConnection.display_name == connection_name,
            ConnectorConnection.purpose == "support_inbound",
        )
    ).all()
    mailbox_ids = {
        connection.support_mailbox_id
        for connection in connections
        if connection.support_mailbox_id is not None
    }
    for connection in connections:
        session.delete(connection)
    if mailbox_ids:
        mailboxes = session.scalars(
            select(SupportMailbox).where(SupportMailbox.id.in_(mailbox_ids))
        ).all()
        for mailbox in mailboxes:
            session.delete(mailbox)

    session.commit()
    return len(ticket_ids)


def _run_test(session: Any, user_id: uuid.UUID, count: int) -> None:
    if count < 26 or count > 100:
        raise ValueError("--count must be between 26 and 100 to test the 25-message cap")

    limits, unlimited = effective_limits(session, user_id)
    configured_limit = limits["email_ingestion_per_run"]
    if unlimited:
        raise RuntimeError(
            "This user has unlimited access, so the normal email ingestion cap "
            "is bypassed. Use a standard test user with finite limits."
        )
    if configured_limit != 25:
        raise RuntimeError(
            f"Expected email_ingestion_per_run=25, but this user currently has "
            f"{configured_limit}. Check global limits and user overrides first."
        )

    run_id = uuid.uuid4().hex[:12]
    mailbox_name = f"AWC Email Limit Test {run_id}"
    support_email = f"awc-limit-{run_id}@example.invalid"
    connected_account_id = f"awc-email-limit-test-{run_id}"

    mailbox = SupportMailbox(
        user_id=user_id,
        support_email=support_email,
        subject_keywords=[],
        batch_size=MAX_BATCH_SIZE,
        is_enabled=True,
    )
    session.add(mailbox)
    session.flush()

    connection = ConnectorConnection(
        user_id=user_id,
        provider="gmail",
        purpose="support_inbound",
        display_name=mailbox_name,
        toolkit_slug="gmail",
        auth_config_id="awc-email-limit-test",
        composio_user_id=f"awc-email-limit-test-{run_id}",
        connected_account_id=connected_account_id,
        support_mailbox_id=mailbox.id,
        status="connected",
    )
    session.add(connection)
    session.commit()
    session.refresh(connection)

    messages = _make_messages(run_id, count)
    scoped_session = ConnectionScopedSession(session, connection.id)
    print(f"Starting synthetic email-ingestion test. Run ID: {run_id}")
    print(f"Expected result: {min(count, configured_limit)} tickets from {count} messages.")

    # Simulate paginated Composio responses. The real worker still controls
    # requested page sizes, remaining-run calculations, and loop boundaries.
    def fake_fetch_batch(
        _db: Any,
        _connection: ConnectorConnection,
        requested_size: int,
        *,
        page_token: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        offset = int(page_token or 0)
        page = messages[offset : offset + requested_size]
        next_offset = offset + len(page)
        next_token = str(next_offset) if next_offset < len(messages) else None
        return page, next_token

    # Persist clearly marked rows so the user can inspect them in the UI/DB.
    # Classification and workflow dispatch are intentionally excluded from
    # this quota-only test.
    def fake_persist(
        db: Any,
        *,
        user_id: uuid.UUID,
        source: str,
        external_id: str,
        customer_email: str | None,
        subject: str,
        body: str,
        **_kwargs: Any,
    ) -> tuple[str, SupportTicket, None]:
        ticket = SupportTicket(
            user_id=user_id,
            customer_email=customer_email,
            subject=subject,
            body=body,
            source=source,
            status="triaged",
            priority="normal",
            triage={
                "ingestion_source": "awc_email_limit_test",
                "test_run_id": run_id,
            },
            source_metadata={
                "provider": "gmail",
                "test_marker": f"AWC-EMAIL-LIMIT-TEST-{run_id}",
                "test_run_id": run_id,
            },
        )
        db.add(ticket)
        db.flush()
        db.add(
            IntegrationEvent(
                user_id=user_id,
                source="email",
                external_id=external_id,
                outcome="created",
                ticket_id=ticket.id,
            )
        )
        db.commit()
        db.refresh(ticket)
        return "created", ticket, None

    import app.services.email_ingestion_worker as worker

    original_fetch = worker._fetch_batch
    original_mark_read = worker._mark_gmail_message_read
    original_persist = worker.persist_external_ticket

    try:
        worker._fetch_batch = fake_fetch_batch
        worker._mark_gmail_message_read = lambda *_args, **_kwargs: None
        worker.persist_external_ticket = fake_persist

        result = poll_support_mailboxes(
            scoped_session,
            batch_size=MAX_BATCH_SIZE,
            max_batches_per_connection=2,
        )
    finally:
        worker._fetch_batch = original_fetch
        worker._mark_gmail_message_read = original_mark_read
        worker.persist_external_ticket = original_persist

        # Keep the generated tickets for inspection, but remove the temporary
        # synthetic mailbox/connection so Celery Beat cannot poll it later.
        session.delete(connection)
        session.delete(mailbox)
        session.commit()

    expected = min(count, configured_limit)
    print("\n=== Email ingestion limit test ===")
    print(f"Run ID:             {run_id}")
    print(f"Subject marker:     [AWC-EMAIL-LIMIT-TEST-{run_id}]")
    print(f"Synthetic messages: {count}")
    print(f"Configured limit:   {configured_limit}")
    print(f"Worker fetched:     {result['fetched']}")
    print(f"Tickets created:    {result['created']}")
    print(f"Remaining:          {count - result['fetched']}")
    print(f"Skipped:            {result['skipped']}")
    print(f"Duplicates:         {result['duplicates']}")
    print(f"Errors:             {result['errors']}")

    if result["fetched"] != expected or result["created"] != expected:
        raise RuntimeError(
            f"Limit test failed: expected {expected} fetched/created, "
            f"got {result['fetched']} fetched and {result['created']} created. "
            f"Keep Run ID {run_id} for inspection/cleanup."
        )

    print("\nPASS: the worker respected the 25-message per-run limit.")
    print("The generated tickets remain available for inspection.")
    print(
        "Cleanup command: "
        f"python -m scripts.test_email_ingestion_limit --cleanup {run_id}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Test the email worker's per-run limit with synthetic Gmail messages."
    )
    parser.add_argument("--user-id", help="UUID of a standard user with finite limits")
    parser.add_argument(
        "--count",
        type=int,
        default=30,
        help="Synthetic messages to offer to the worker (26-100; default: 30)",
    )
    parser.add_argument(
        "--cleanup",
        metavar="RUN_ID",
        help="Delete test tickets and temporary mailbox resources for this run",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    with SessionLocal() as session:
        if args.cleanup:
            deleted = _cleanup_run(session, args.cleanup)
            print(f"Removed {deleted} test tickets for run {args.cleanup}.")
            return

        if not args.user_id:
            parser.error("--user-id is required unless --cleanup is used")

        try:
            user_id = uuid.UUID(args.user_id)
        except ValueError as exc:
            raise SystemExit("--user-id must be a valid UUID") from exc

        _run_test(session, user_id, args.count)


if __name__ == "__main__":
    main()
