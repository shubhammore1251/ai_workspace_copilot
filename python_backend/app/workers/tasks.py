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
def process_chat_execution(
    self,
    execution_id: str,
    selected_connection_id: str | None = None,
    selected_action_name: str | None = None,
) -> dict[str, str]:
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

        # A conversation turn that includes uploads must not start retrieval
        # until every attached file has finished ingestion successfully.
        attached_files = list(
            db.scalars(
                select(FileRecord).where(
                    FileRecord.user_id == user_id,
                    FileRecord.conversation_id == conversation_id,
                    FileRecord.message_id == user_message_id,
                    FileRecord.deletion_status == "active",
                )
            ).all()
        )
        incomplete_files = [
            record
            for record in attached_files
            if record.ingestion_status != "completed"
        ]
        if incomplete_files:
            failed_names = [
                record.original_filename
                for record in incomplete_files
                if record.ingestion_status == "failed"
            ]
            execution.status = "failed"
            execution.error_message = (
                "One or more attached files could not be indexed: "
                + ", ".join(failed_names)
                if failed_names
                else "Attached files are not fully indexed yet. Please retry."
            )[:2000]
            execution.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "failed", "execution_id": execution_id}

        try:
            user_message, assistant_message, citations, metadata = process_chat_message(
                db=db,
                user_id=user_id,
                conversation_id=conversation_id,
                content=content,
                existing_user_message_id=user_message_id,
                selected_connection_id=uuid.UUID(selected_connection_id)
                if selected_connection_id
                else None,
                selected_action_name=selected_action_name,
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
    name="awc.execute_automation",
    acks_late=True,
    reject_on_worker_lost=True,
)
def execute_automation(self, execution_id: str) -> dict[str, str]:
    """Execute one persisted automation run and record its terminal outcome."""
    from app.models.automation_rule import AutomationExecution, AutomationRule
    from app.models.connector_connection import ConnectorConnection
    from app.services.composio_tool_service import execute_composio_tool_for_connection
    from app.tools.registry import classify_tool_name, provider_for_tool_name

    execution_uuid = uuid.UUID(execution_id)
    with SessionLocal() as db:
        execution = db.scalar(
            select(AutomationExecution)
            .where(AutomationExecution.id == execution_uuid)
            .with_for_update()
        )
        if execution is None:
            return {"status": "missing", "execution_id": execution_id}
        if execution.status in {"succeeded", "failed", "skipped"}:
            return {"status": execution.status, "execution_id": execution_id}

        rule = db.scalar(
            select(AutomationRule).where(
                AutomationRule.id == execution.rule_id,
                AutomationRule.user_id == execution.user_id,
            )
        )
        connection = db.scalar(
            select(ConnectorConnection).where(
                ConnectorConnection.id == execution.connection_id,
                ConnectorConnection.user_id == execution.user_id,
                ConnectorConnection.provider == (rule.provider if rule else None),
                ConnectorConnection.status == "connected",
                ConnectorConnection.connected_account_id.is_not(None),
                ConnectorConnection.purpose == "general",
            )
        )
        if (
            rule is None
            or connection is None
            or not execution.action_type
            or provider_for_tool_name(execution.action_type) != connection.provider
            or classify_tool_name(execution.action_type, connection.provider) != "write"
        ):
            execution.status = "failed"
            execution.error = "Automation rule or connected account is no longer valid."
            execution.detail = "Execution stopped before the external action."
            execution.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "failed", "execution_id": execution_id}

        execution.status = "running"
        execution.started_at = datetime.now(timezone.utc)
        execution.celery_task_id = self.request.id
        execution.detail = "Executing configured integration action."
        db.commit()

        try:
            output = execute_composio_tool_for_connection(
                db,
                connection,
                execution.action_type,
                dict(execution.action_input or {}),
                expected_access="write",
            )
            execution = db.get(AutomationExecution, execution_uuid)
            if execution is None:
                return {"status": "missing", "execution_id": execution_id}
            execution.status = "succeeded"
            execution.result = json.loads(json.dumps(output, default=str))
            execution.error = None
            execution.detail = "Integration action executed successfully."
            execution.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "succeeded", "execution_id": execution_id}
        except Exception as exc:
            db.rollback()
            logger.exception("Automation execution %s failed", execution_id)
            failed = db.get(AutomationExecution, execution_uuid)
            if failed is not None:
                failed.status = "failed"
                failed.error = str(exc)[:4000]
                failed.detail = "Integration action failed."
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
    """Generate a support draft and deliver it automatically only when the safety gate passes."""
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
            requires_human_review = (draft or {}).get("requires_human_review", True)
            if ticket.status not in {"possible_duplicate", "escalated", "resolved"}:
                ticket.status = (
                    "awaiting_review" if requires_human_review else "auto_reply_pending"
                )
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
                if requires_human_review:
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
                else:
                    update_stage(
                        workflow_run,
                        "human_review",
                        "skipped",
                        "Ticket passed the conservative automatic-send safety gate.",
                    )
                    update_stage(
                        workflow_run,
                        "outcome_recorded",
                        "running",
                        "Sending the evidence-backed response.",
                    )
                    workflow_run.status = "running"
            db.commit()
            if not requires_human_review:
                from app.services.ticket_email_service import send_ticket_reply

                try:
                    send_ticket_reply(
                        db,
                        ticket_id=ticket_uuid,
                        user_id=user_uuid,
                        automatic=True,
                    )
                    if workflow_run is not None:
                        workflow_run.status = "completed"
                        workflow_run.completed_at = datetime.now(timezone.utc)
                        update_stage(
                            workflow_run,
                            "outcome_recorded",
                            "completed",
                            "Automatic response sent successfully.",
                        )
                        db.commit()
                except Exception as send_exc:
                    logger.exception(
                        "Automatic support reply failed for ticket %s", ticket_id
                    )
                    failed_ticket = db.get(SupportTicket, ticket_uuid)
                    if failed_ticket is not None:
                        failed_ticket.status = "awaiting_review"
                        failed_ticket.resolution = {
                            **(failed_ticket.resolution or {}),
                            "requires_human_review": True,
                            "auto_send_eligible": False,
                            "review_status": "pending_human_review",
                            "email_send_status": (
                                (failed_ticket.resolution or {}).get(
                                    "email_send_status"
                                )
                                or "not_sent"
                            ),
                            "email_send_retryable": (
                                (failed_ticket.resolution or {}).get(
                                    "email_send_retryable"
                                )
                                is True
                            ),
                            "email_send_error": str(send_exc)[:1000],
                        }
                    if workflow_run is not None:
                        workflow_run.status = "failed"
                        workflow_run.error_message = (
                            "Automatic email reply could not be completed."
                        )
                        workflow_run.completed_at = datetime.now(timezone.utc)
                    db.commit()
            # Persist durable ticket intelligence after the final workflow state is known.
            try:
                from app.services.ticket_intelligence_service import (
                    upsert_ticket_intelligence,
                )

                final_ticket = db.get(SupportTicket, ticket_uuid)
                if final_ticket is not None:
                    upsert_ticket_intelligence(db, final_ticket)
            except Exception:
                db.rollback()
                logger.exception(
                    "Could not persist ticket intelligence for %s", ticket_id
                )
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


@celery_app.task(
    bind=True,
    name="awc.process_ticket_chat_execution",
    acks_late=True,
    reject_on_worker_lost=True,
)
def process_ticket_chat_execution(self, execution_id: str) -> dict[str, str]:
    """Generate and persist a ticket-scoped assistant answer in the worker."""
    from app.core.config import settings
    from app.core.execution_logging import execution_log_context
    from app.models import (
        TicketChatExecution,
        TicketConversation,
        TicketConversationMessage,
    )
    from app.services.ticket_intelligence_service import (
        retrieve_ticket_context,
        customer_ticket_history,
        build_ticket_chat_system_prompt,
    )
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI
    from sqlalchemy import select

    execution_uuid = uuid.UUID(execution_id)
    with SessionLocal() as db:
        execution = db.scalar(
            select(TicketChatExecution)
            .where(TicketChatExecution.id == execution_uuid)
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

        with execution_log_context(
            user_id=execution.user_id,
            ticket_id=execution.ticket_id,
            conversation_id=execution.conversation_id,
            workflow="ticket_chat",
            execution_id=execution.id,
        ):
            try:
                ticket = db.get(SupportTicket, execution.ticket_id)
                conversation = db.get(TicketConversation, execution.conversation_id)
                user_message = db.get(
                    TicketConversationMessage, execution.user_message_id
                )
                if not ticket or not conversation or not user_message:
                    raise RuntimeError(
                        "Ticket conversation context is no longer available."
                    )
                if (
                    ticket.user_id != execution.user_id
                    or conversation.user_id != execution.user_id
                    or conversation.ticket_id != ticket.id
                    or user_message.conversation_id != conversation.id
                ):
                    raise PermissionError(
                        "Ticket chat execution ownership validation failed."
                    )

                question = user_message.content.strip()
                context = retrieve_ticket_context(
                    db, execution.user_id, ticket, question
                )
                history = customer_ticket_history(db, execution.user_id, ticket)

                policy_context = ""
                policy_sources = []
                if question.strip():
                    # Always search the user's workspace knowledge and this
                    # ticket conversation's indexed files. Retrieval is not a
                    # separate agent/LLM call; it is a scoped evidence lookup.
                    from app.services.retrieval_service import retrieve

                    retrieved = retrieve(
                        db,
                        execution.user_id,
                        question,
                        conversation.id,
                        candidate_k=12,
                        result_k=6,
                        max_context_chars=10000,
                    )
                    policy_context = str(retrieved.get("context") or "")[:10000]
                    policy_sources = retrieved.get("sources") or []

                    lowered_question = question.casefold()
                    web_intent_terms = (
                        "search the web",
                        "web search",
                        "search online",
                        "on the internet",
                        "latest",
                        "current",
                        "currently",
                        "today",
                        "recent",
                        "news",
                        "public information",
                        "external information",
                    )
                    if any(term in lowered_question for term in web_intent_terms):
                        from app.agents.knowledge.agent import (
                            search_additional_web_evidence,
                        )

                        web_results = search_additional_web_evidence(
                            query=question,
                            original_query=question,
                            existing_urls={
                                str(source.get("url"))
                                for source in policy_sources
                                if isinstance(source, dict) and source.get("url")
                            },
                            limit=5,
                        )
                        if web_results:
                            web_context = "\\n\\n".join(
                                f"Source: {item['title']}\\nURL: {item['url']}\\n{item['content'][:1800]}"
                                for item in web_results
                            )
                            policy_context = (
                                policy_context
                                + "\\n\\nPublic web evidence:\\n"
                                + web_context
                            )[:14000]
                            policy_sources.extend(
                                {
                                    "source_type": "web",
                                    "source": item["title"],
                                    "title": item["title"],
                                    "url": item["url"],
                                    "citation": f"[{item['title']}]",
                                    "excerpt": item["content"][:1200],
                                }
                                for item in web_results
                            )

                prior = db.scalars(
                    select(TicketConversationMessage)
                    .where(
                        TicketConversationMessage.conversation_id == conversation.id,
                        TicketConversationMessage.id != user_message.id,
                    )
                    .order_by(TicketConversationMessage.created_at.desc())
                    .limit(6)
                ).all()
                prior.reverse()

                tool_result = None
                if execution.selected_connection_id and execution.selected_action_name:
                    from app.agents.tools_agent.agent import run_tools_actions_agent

                    prior_context = "\\n".join(
                        f"{'Customer' if item.role == 'user' else 'Assistant'}: {item.content[:1800]}"
                        for item in prior[-8:]
                    )
                    tool_query = (
                        f"Ticket: {ticket.subject}\\n"
                        f"Ticket facts: {json.dumps(context.get('facts') or {}, ensure_ascii=False, default=str)[:3000]}\\n"
                        f"Conversation context:\\n{prior_context}\\n"
                        f"Current user request: {question}"
                    )
                    tool_result = run_tools_actions_agent(
                        db=db,
                        user_id=execution.user_id,
                        query=tool_query,
                        conversation_id=None,
                        selected_connection_id=execution.selected_connection_id,
                        selected_action_name=execution.selected_action_name,
                        ticket_conversation_id=conversation.id,
                        ticket_origin_message_id=user_message.id,
                    )

                # A selected integration action is an execution request, not a
                # request for another conversational draft. Surface its result
                # directly and stop the normal Ticket Assistant generation path.
                if execution.selected_connection_id and execution.selected_action_name:
                    tool_summary = (
                        str((tool_result or {}).get("summary") or "").strip()
                        if isinstance(tool_result, dict)
                        else ""
                    )
                    tool_data = (
                        (tool_result or {}).get("data") or {}
                        if isinstance(tool_result, dict)
                        else {}
                    )
                    pending = (
                        tool_data.get("pending_action")
                        if isinstance(tool_data, dict)
                        else None
                    )
                    if pending:
                        answer = (
                            f"Approval required: {tool_summary}\n\n"
                            "Review the pending action below. No email or other external change "
                            "has been made yet."
                        )
                    elif (tool_result or {}).get("status") == "failed":
                        answer = tool_summary or (
                            "The selected integration action could not be prepared. "
                            "No external change was made."
                        )
                    else:
                        answer = tool_summary or (
                            "The selected integration action finished without returning "
                            "an approval request. Verify its execution status before proceeding."
                        )

                    db.add(
                        TicketConversationMessage(
                            conversation_id=conversation.id,
                            role="assistant",
                            content=answer,
                            citations=[],
                        )
                    )
                    conversation.updated_at = datetime.now(timezone.utc)
                    execution.status = "completed"
                    execution.error_message = None
                    execution.completed_at = datetime.now(timezone.utc)
                    db.commit()
                    logger.info(
                        "Ticket assistant selected integration action completed: action=%s pending_approval=%s",
                        execution.selected_action_name,
                        bool(pending),
                    )
                    return {"status": "completed", "execution_id": execution_id}

                system_prompt = build_ticket_chat_system_prompt(question)
                messages = [SystemMessage(content=system_prompt)]
                messages.extend(
                    HumanMessage(content=item.content[:2500])
                    if item.role == "user"
                    else AIMessage(content=item.content[:2500])
                    for item in prior
                )
                evidence_packet = {
                    "current_ticket": {
                        "id": str(ticket.id),
                        "subject": ticket.subject,
                        "status": ticket.status,
                    },
                    "ticket_facts": context.get("facts"),
                    "ticket_summary": context.get("summary"),
                    "ticket_evidence": context.get("vector_evidence"),
                    "related_customer_tickets": history,
                    "support_policy_evidence": policy_context,
                    "public_web_search_requested": any(
                        term in question.casefold()
                        for term in (
                            "search the web",
                            "web search",
                            "search online",
                            "on the internet",
                            "latest",
                            "current",
                            "currently",
                            "today",
                            "recent",
                            "news",
                            "public information",
                            "external information",
                        )
                    ),
                    "selected_tool_result": tool_result,
                    "latest_operator_question": question,
                }
                messages.append(
                    HumanMessage(
                        content=json.dumps(
                            evidence_packet, ensure_ascii=False, default=str
                        )[:20000]
                    )
                )
                result = ChatOpenAI(
                    model=settings.open_ai_model,
                    api_key=settings.openai_api_key,
                    reasoning_effort="medium",
                    timeout=settings.openai_model_timeout,
                    max_retries=2,
                ).invoke(messages)
                answer = (
                    result.content.strip() if isinstance(result.content, str) else ""
                )
                if not answer:
                    raise ValueError("The model returned an empty response.")

                citations = [
                    {
                        "source_type": "support_ticket",
                        "source": f"Ticket {ticket.id}: {ticket.subject}",
                        "citation": f"[Ticket {ticket.id}]",
                    }
                ]
                if isinstance(policy_sources, list):
                    citations.extend(policy_sources)

                db.add(
                    TicketConversationMessage(
                        conversation_id=conversation.id,
                        role="assistant",
                        content=answer,
                        citations=citations,
                    )
                )
                conversation.updated_at = datetime.now(timezone.utc)
                execution.status = "completed"
                execution.error_message = None
                execution.completed_at = datetime.now(timezone.utc)
                db.commit()
                logger.info("Ticket assistant background generation completed")
                return {"status": "completed", "execution_id": execution_id}
            except Exception as exc:
                db.rollback()
                failed = db.get(TicketChatExecution, execution_uuid)
                if failed:
                    failed.status = "failed"
                    failed.error_message = str(exc)[:2000]
                    failed.completed_at = datetime.now(timezone.utc)
                    db.commit()
                logger.exception("Ticket assistant background generation failed")
                return {"status": "failed", "execution_id": execution_id}
