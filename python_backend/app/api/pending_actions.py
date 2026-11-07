import uuid
from typing import Annotated

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models import Conversation, Message, User
from app.schemas.pending_actions import (
    PendingActionDecisionResponse,
    PendingActionResponse,
)
from app.services.pending_action_service import (
    approve_and_execute_pending_action,
    deny_pending_action,
    list_pending_actions,
)

router = APIRouter(prefix="/pending-actions", tags=["Pending Actions"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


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


def _action_outcome_message(action) -> str:
    provider = str(action.provider or "").lower()
    arguments = action.arguments or {}
    if action.status == "executed":
        if provider in {"gmail", "google_mail"}:
            recipient = str(
                arguments.get("recipient_email") or arguments.get("to") or ""
            ).strip()
            return (
                f"Action completed successfully. Email sent to {recipient}."
                if recipient
                else "Action completed successfully. Email sent."
            )
        if provider == "slack":
            channel = str(
                arguments.get("channel_name")
                or arguments.get("channel")
                or arguments.get("channel_id")
                or ""
            ).strip()
            return (
                f"Action completed successfully. Slack message posted in {channel}."
                if channel
                else "Action completed successfully. Slack message posted."
            )
        return "Action completed successfully."
    if action.status == "failed":
        return "Action failed. The external service did not confirm that the operation succeeded."
    if action.status == "denied":
        return "Action cancelled. No external change was made."
    if action.status == "expired":
        return "Approval expired. No action was executed."
    return f"Action status: {action.status}."


def _assistant_result_message(
    db: Session, user_id: uuid.UUID, action
) -> Message | None:
    """Do not append a duplicate assistant bubble; the originating action card owns its outcome."""
    return None


@router.post(
    "/{action_id}/approve",
    response_model=PendingActionDecisionResponse,
    dependencies=[Depends(require_csrf)],
)
def approve_action(action_id: uuid.UUID, db: DbSession, current_user: CurrentUser):
    action = approve_and_execute_pending_action(db, current_user.id, action_id)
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
