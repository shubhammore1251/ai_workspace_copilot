from types import SimpleNamespace
import uuid

from sqlalchemy.dialects import postgresql

from app.services.ticket_ingestion import detect_duplicate


class _ScalarResult:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _FakeDb:
    def __init__(self, rows):
        self.rows = rows
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return _ScalarResult(self.rows)


def test_duplicate_detection_excludes_current_ticket_during_resolution():
    user_id = uuid.uuid4()
    current_ticket_id = uuid.uuid4()
    older_ticket = SimpleNamespace(
        id=uuid.uuid4(),
        subject="Payment failed during checkout",
        body="The payment failed during checkout and the order was not created.",
    )
    db = _FakeDb([older_ticket])

    duplicate = detect_duplicate(
        db,
        user_id,
        "customer@example.com",
        older_ticket.subject,
        older_ticket.body,
        exclude_ticket_id=current_ticket_id,
    )

    assert duplicate is older_ticket
    sql = str(db.statement.compile(dialect=postgresql.dialect()))
    assert "support_tickets.id !=" in sql
    assert db.statement.compile(dialect=postgresql.dialect()).params["id_1"] == current_ticket_id
