"""Permanently delete a ticket and the data that belongs to it.

External stores are cleared first: if one fails, the ticket stays and the
operator can retry. LLM usage and security records are kept without the ticket
link, because they are billing and audit history.
"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.llm import UsageContext
from app.llm.embeddings import TrackedOpenAIEmbeddings
from app.models import (
    FileRecord,
    SupportTicket,
    TicketChatExecution,
    TicketConversation,
    TicketConversationMessage,
    TicketWorkflowRun,
)
from app.models.automation_rule import AutomationExecution
from app.models.integration_credential import IntegrationEvent
from app.models.pending_action import PendingAction
from app.models.ticket_intelligence import TicketIntelligence
from app.services.b2_storage import delete_file
from app.services.ticket_intelligence_service import TICKET_INTELLIGENCE_COLLECTION
from app.services.retrieval.qdrant_store import (
    delete_by_metadata,
    get_qdrant_vector_store,
)
from app.services.document_ingestion import delete_file_vectors


def _delete_ticket_vectors(ticket: SupportTicket) -> None:
    if not settings.openai_api_key.strip():
        return
    store = get_qdrant_vector_store(
        collection_name=TICKET_INTELLIGENCE_COLLECTION,
        embeddings=TrackedOpenAIEmbeddings(
            context=UsageContext(
                workflow="ticket_intelligence",
                agent_name="ticket_intelligence",
                operation="ticket_delete",
                user_id=ticket.user_id,
            )
        ),
    )
    delete_by_metadata(store, {"ticket_id": str(ticket.id)})


def delete_ticket(db: Session, ticket: SupportTicket) -> None:
    files = db.scalars(
        select(FileRecord).where(FileRecord.ticket_id == ticket.id)
    ).all()
    for record in files:
        delete_file_vectors(record.id)
        delete_file(record.storage_key)
    _delete_ticket_vectors(ticket)

    conversations = select(TicketConversation.id).where(
        TicketConversation.ticket_id == ticket.id
    )
    db.execute(
        delete(PendingAction).where(
            PendingAction.ticket_conversation_id.in_(conversations)
        )
    )
    db.execute(
        delete(TicketChatExecution).where(TicketChatExecution.ticket_id == ticket.id)
    )
    for record in files:
        db.delete(record)
    db.flush()
    db.execute(
        delete(TicketConversationMessage).where(
            TicketConversationMessage.conversation_id.in_(conversations)
        )
    )
    for model in (
        TicketConversation,
        TicketIntelligence,
        TicketWorkflowRun,
        AutomationExecution,
        IntegrationEvent,
    ):
        db.execute(delete(model).where(model.ticket_id == ticket.id))
    db.delete(ticket)
    db.commit()
