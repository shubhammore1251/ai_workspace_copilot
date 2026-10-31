import json
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import (
    AgentExecution,
    Message,
    SupportTicket,
    FileRecord,
    TicketWorkflowRun,
)
from app.services.chat_service import process_chat_message
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="awc.healthcheck")
def healthcheck() -> dict[str, str]:
    """Small operational task used to verify the broker and worker."""
    return {"status": "ok", "service": "ai-workspace-copilot-worker"}


@celery_app.task(
    bind=True,
    name="awc.process_chat_execution",
    acks_late=True,
    reject_on_worker_lost=True,
)
def process_chat_execution(self, execution_id: str) -> dict[str, str]:
    """Run one persisted chat execution and save its result in PostgreSQL."""
    execution_uuid = uuid.UUID(execution_id)

    with SessionLocal() as db:
        execution = db.scalar(
            select(AgentExecution)
            .where(AgentExecution.id == execution_uuid)
            .with_for_update()
        )
        if execution is None:
            return {"status": "missing", "execution_id": execution_id}
        if execution.status in {"completed", "failed"}:
            return {"status": execution.status, "execution_id": execution_id}

        execution.status = "running"
        execution.started_at = datetime.now(timezone.utc)
        execution.celery_task_id = self.request.id
        db.commit()

        user_id = execution.user_id
        conversation_id = execution.conversation_id
        user_message_id = execution.user_message_id
        user_message = db.get(Message, user_message_id)
        if user_message is None:
            execution.status = "failed"
            execution.error_message = "The original user message no longer exists."
            execution.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "failed", "execution_id": execution_id}
        content = user_message.content

        try:
            user_message, assistant_message, citations, metadata = process_chat_message(
                db=db,
                user_id=user_id,
                conversation_id=conversation_id,
                content=content,
                existing_user_message_id=user_message_id,
            )
            execution = db.get(AgentExecution, execution_uuid)
            if execution is None:
                return {"status": "missing", "execution_id": execution_id}

            execution.status = "completed"
            execution.assistant_message_id = assistant_message.id
            execution.citations = json.loads(json.dumps(citations, default=str))
            execution.execution_metadata = json.loads(json.dumps(metadata, default=str))
            execution.error_message = None
            execution.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "completed", "execution_id": execution_id}

        except Exception as exc:
            db.rollback()
            logger.exception("Background chat execution %s failed", execution_id)
            failed = db.get(AgentExecution, execution_uuid)
            if failed is not None:
                failed.status = "failed"
                failed.error_message = (
                    str(
                        getattr(exc, "detail", None)
                        or "The agent workflow failed. Please retry."
                    )
                )[:2000]
                failed.completed_at = datetime.now(timezone.utc)
                db.commit()
            return {"status": "failed", "execution_id": execution_id}


@celery_app.task(
    bind=True,
    name="awc.resolve_support_ticket",
    acks_late=True,
    reject_on_worker_lost=True,
)
def resolve_support_ticket(
    self, ticket_id: str, user_id: str, tool_query: str | None = None
) -> dict[str, str]:
    """Generate a support draft in the worker; never send customer email."""
    from app.agents.supervisor.graph import run_support_ticket_workflow

    ticket_uuid = uuid.UUID(ticket_id)
    user_uuid = uuid.UUID(user_id)
    with SessionLocal() as db:
        ticket = db.scalar(
            select(SupportTicket)
            .where(
                SupportTicket.id == ticket_uuid,
                SupportTicket.user_id == user_uuid,
            )
            .with_for_update()
        )
        if ticket is None:
            return {"status": "missing", "ticket_id": ticket_id}
        from app.services.ticket_workflow_service import (
            update_stage,
            latest_workflow_run,
        )

        resolution = dict(ticket.resolution or {})
        if resolution.get("execution_status") == "completed":
            return {"status": "completed", "ticket_id": ticket_id}
        workflow_run = latest_workflow_run(db, ticket_uuid)
        if workflow_run is not None and workflow_run.status in {
            "completed",
            "awaiting_review",
        }:
            return {"status": workflow_run.status, "ticket_id": ticket_id}
        if workflow_run is not None:
            workflow_run.status = "running"
            workflow_run.started_at = workflow_run.started_at or datetime.now(
                timezone.utc
            )
            update_stage(
                workflow_run,
                "knowledge_retrieval",
                "running",
                "Retrieving relevant company knowledge.",
            )
            db.add(workflow_run)
        resolution["execution_status"] = "running"
        resolution["celery_task_id"] = self.request.id
        ticket.resolution = resolution
        db.commit()
        try:
            draft = run_support_ticket_workflow(
                db=db,
                user_id=user_uuid,
                ticket=ticket,
                tool_query=tool_query,
            )
            ticket = db.get(SupportTicket, ticket_uuid)
            if ticket is None:
                return {"status": "missing", "ticket_id": ticket_id}
            ticket.resolution = {
                **(draft or {}),
                "execution_status": "completed",
                "celery_task_id": self.request.id,
            }
            if ticket.status not in {"possible_duplicate", "escalated", "resolved"}:
                ticket.status = "awaiting_review"
            if workflow_run is not None:
                trace = (draft or {}).get("execution_trace") or []
                knowledge_events = [
                    item
                    for item in trace
                    if str(item.get("node", "")).lower()
                    in {"knowledge", "knowledge_agent", "retrieve_knowledge"}
                ]
                if knowledge_events:
                    update_stage(
                        workflow_run,
                        "knowledge_retrieval",
                        "completed",
                        "Knowledge retrieval completed.",
                    )
                else:
                    update_stage(
                        workflow_run,
                        "knowledge_retrieval",
                        "completed",
                        "Knowledge retrieval stage completed.",
                    )
                update_stage(
                    workflow_run,
                    "draft_generation",
                    "completed",
                    "Suggested reply generated.",
                )
                update_stage(
                    workflow_run,
                    "human_review",
                    "awaiting_review",
                    "Awaiting reviewer decision.",
                )
                update_stage(
                    workflow_run,
                    "outcome_recorded",
                    "pending",
                    "Will be recorded after review.",
                )
                workflow_run.status = "awaiting_review"
            db.commit()
            return {"status": "completed", "ticket_id": ticket_id}
        except Exception:
            db.rollback()
            logger.exception(
                "Background support resolution failed for ticket %s", ticket_id
            )
            ticket = db.get(SupportTicket, ticket_uuid)
            if ticket is not None:
                ticket.resolution = {
                    **(ticket.resolution or {}),
                    "execution_status": "failed",
                    "execution_error": "Could not generate a resolution draft. No customer message was sent.",
                    "celery_task_id": self.request.id,
                }
                workflow_run = latest_workflow_run(db, ticket_uuid)
                if workflow_run is not None:
                    workflow_run.status = "failed"
                    workflow_run.error_message = "Could not generate a resolution draft. No customer message was sent."
                    update_stage(
                        workflow_run,
                        "draft_generation",
                        "failed",
                        workflow_run.error_message,
                    )
                    update_stage(
                        workflow_run,
                        "outcome_recorded",
                        "failed",
                        "Resolution workflow failed.",
                    )
                    workflow_run.completed_at = datetime.now(timezone.utc)
                db.commit()
            return {"status": "failed", "ticket_id": ticket_id}


@celery_app.task(
    bind=True,
    name="awc.ingest_document",
    acks_late=True,
    reject_on_worker_lost=True,
)
def ingest_document(self, file_id: str, user_id: str) -> dict[str, str | int]:
    """Extract, chunk, embed and index an owned document outside the API process."""
    from app.services.document_ingestion import ingest_file

    file_uuid = uuid.UUID(file_id)
    user_uuid = uuid.UUID(user_id)
    with SessionLocal() as db:
        record = db.scalar(
            select(FileRecord).where(
                FileRecord.id == file_uuid,
                FileRecord.user_id == user_uuid,
                FileRecord.deletion_status == "active",
            )
        )
        if record is None:
            return {"status": "missing", "file_id": file_id, "chunks_indexed": 0}
        if record.ingestion_status == "completed":
            return {"status": "completed", "file_id": file_id, "chunks_indexed": 0}
        try:
            chunks = ingest_file(db, record)
            return {"status": "completed", "file_id": file_id, "chunks_indexed": chunks}
        except Exception:
            logger.exception(
                "Background document ingestion failed for file %s", file_id
            )
            return {"status": "failed", "file_id": file_id, "chunks_indexed": 0}


@celery_app.task(name="awc.poll_support_mailboxes", acks_late=True)
def poll_support_mailboxes_task() -> dict[str, int]:
    """Poll one bounded unread batch from each configured support mailbox."""
    from app.services.email_ingestion_worker import poll_support_mailboxes

    with SessionLocal() as db:
        return poll_support_mailboxes(db)
