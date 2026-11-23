import uuid
from typing import Annotated

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_workspace_user, require_csrf
from app.db.session import get_db
from app.models import TicketConversation, TicketConversationMessage, User
from app.schemas.pending_actions import (
    PendingActionApprovalRequest,
    PendingActionDecisionResponse,
    PendingActionResponse,
    PendingActionRevisionRequest,
)
from app.services.pending_action_service import (
    approve_and_execute_pending_action,
    deny_pending_action,
    list_pending_actions,
    revise_pending_action,
)

router = APIRouter(prefix="/pending-actions", tags=["Pending Actions"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_workspace_user)]


@router.get("", response_model=list[PendingActionResponse])
def get_pending_actions(
    db: DbSession,
    current_user: CurrentUser,
    status_filter: str | None = Query(
        default="pending_approval",
        alias="status",
        pattern="^(pending_approval|approved|denied|executing|executed|failed|expired|all)$",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    ticket_conversation_id: uuid.UUID | None = Query(default=None),
):
    return list_pending_actions(
        db,
        current_user.id,
        status_filter=None if status_filter == "all" else status_filter,
        limit=limit,
        ticket_conversation_id=ticket_conversation_id,
    )


@router.patch(
    "/{action_id}/revise",
    response_model=PendingActionResponse,
    dependencies=[Depends(require_csrf)],
)
def revise_action(
    action_id: uuid.UUID,
    payload: PendingActionRevisionRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    from fastapi import HTTPException
    from app.services.pending_action_service import _owned_action

    current = _owned_action(db, current_user.id, action_id)
    if current.ticket_conversation_id is None:
        raise HTTPException(
            status_code=409,
            detail="Only ticket-scoped approvals can be revised here.",
        )
    try:
        return revise_pending_action(
            db,
            user_id=current_user.id,
            action_id=action_id,
            ticket_conversation_id=current.ticket_conversation_id,
            connection_id=current.connector_connection_id,
            provider=current.provider,
            tool_name=current.tool_name,
            arguments=payload.arguments,
            expected_arguments_sha256=payload.expected_arguments_sha256,
            replace_arguments=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def _action_outcome_message(action) -> str:
    provider = str(action.provider or "").lower()
    arguments = action.arguments or {}
    tool_name = str(action.tool_name or "").upper()
    if action.status == "executed":
        if provider in {"gmail", "google_mail"} or "GMAIL_SEND_EMAIL" in tool_name:
            recipient = str(
                arguments.get("recipient_email") or arguments.get("to") or ""
            ).strip()
            return (
                f"Email sent successfully to {recipient}."
                if recipient
                else "Email sent successfully."
            )
        if provider == "slack" or "SLACK_CHAT_POST_MESSAGE" in tool_name:
            return "Slack message posted successfully."
        return f"{action.tool_name} completed successfully."
    if action.status == "failed":
        detail = str(
            action.error_detail or action.error_code or "Unknown execution error"
        ).strip()
        detail = detail[:600]
        return f"{action.tool_name} failed. {detail}"
    if action.status == "denied":
        return f"{action.tool_name} was cancelled. No external change was made."
    if action.status == "expired":
        return f"Approval for {action.tool_name} expired. No action was executed."
    return f"{action.tool_name} status: {action.status}."


def _assistant_result_message(
    db: Session, user_id: uuid.UUID, action
) -> dict[str, object] | None:
    """Persist one assistant outcome in the originating ticket conversation.

    The action ID in tool_selection makes this operation idempotent, so a
    repeated decision request cannot create duplicate result bubbles.
    """
    conversation_id = action.ticket_conversation_id
    if conversation_id is None:
        return None

    conversation = db.scalar(
        select(TicketConversation).where(
            TicketConversation.id == conversation_id,
            TicketConversation.user_id == user_id,
        )
    )
    if conversation is None:
        return None

    existing_messages = db.scalars(
        select(TicketConversationMessage).where(
            TicketConversationMessage.conversation_id == conversation_id,
            TicketConversationMessage.role == "assistant",
        )
    ).all()
    action_id = str(action.id)
    existing = next(
        (
            item
            for item in existing_messages
            if isinstance(item.tool_selection, dict)
            and item.tool_selection.get("pending_action_id") == action_id
        ),
        None,
    )
    if existing is None:
        existing = TicketConversationMessage(
            conversation_id=conversation_id,
            role="assistant",
            content=_action_outcome_message(action),
            citations=[],
            tool_selection={
                "kind": "pending_action_result",
                "pending_action_id": action_id,
                "provider": action.provider,
                "tool_name": action.tool_name,
                "status": action.status,
            },
        )
        db.add(existing)
        conversation.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)

    return {
        "id": str(existing.id),
        "role": existing.role,
        "content": existing.content,
        "citations": existing.citations or [],
        "tool_selection": existing.tool_selection,
        "created_at": existing.created_at,
    }


@router.post(
    "/{action_id}/approve",
    response_model=PendingActionDecisionResponse,
    dependencies=[Depends(require_csrf)],
)
def approve_action(
    action_id: uuid.UUID,
    payload: PendingActionApprovalRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    action = approve_and_execute_pending_action(
        db,
        current_user.id,
        action_id,
        expected_arguments_sha256=payload.expected_arguments_sha256,
    )
    message = _action_outcome_message(action)
    assistant_message = _assistant_result_message(db, current_user.id, action)
    return {
        "action": action,
        "message": message,
        "assistant_message": assistant_message,
    }


@router.post(
    "/{action_id}/deny",
    response_model=PendingActionDecisionResponse,
    dependencies=[Depends(require_csrf)],
)
def deny_action(action_id: uuid.UUID, db: DbSession, current_user: CurrentUser):
    action = deny_pending_action(db, current_user.id, action_id)
    message = _action_outcome_message(action)
    assistant_message = _assistant_result_message(db, current_user.id, action)
    return {
        "action": action,
        "message": message,
        "assistant_message": assistant_message,
    }
