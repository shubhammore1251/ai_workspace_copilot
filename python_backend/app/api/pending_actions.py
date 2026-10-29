import uuid
from typing import Annotated

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models import Conversation, Message, User
from app.schemas.pending_actions import PendingActionDecisionResponse, PendingActionResponse
from app.services.pending_action_service import (
    approve_and_execute_pending_action, deny_pending_action, list_pending_actions,
)

router = APIRouter(prefix="/pending-actions", tags=["Pending Actions"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("", response_model=list[PendingActionResponse])
def get_pending_actions(
    db: DbSession, current_user: CurrentUser,
    status_filter: str | None = Query(default="pending_approval", alias="status", pattern="^(pending_approval|approved|denied|executing|executed|failed|expired|all)$"),
    limit: int = Query(default=50, ge=1, le=100),
):
    return list_pending_actions(db, current_user.id, status_filter=None if status_filter == "all" else status_filter, limit=limit)


def _assistant_result_message(db: Session, user_id: uuid.UUID, action) -> Message | None:
    """Persist an action outcome as an assistant message in its original chat."""
    if action.conversation_id is None:
        return None

    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == action.conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if conversation is None:
        # The action may have outlived a deleted conversation. Never create a
        # message in a conversation the user no longer owns.
        return None

    if action.status == "executed":
        content = f"Action completed successfully: {action.summary}."
    elif action.status == "denied":
        content = f"Action denied: {action.summary}. No external change was made."
    elif action.status == "failed":
        content = (
            f"The approved action failed: {action.summary}. "
            "The external provider did not confirm success."
        )
    elif action.status == "expired":
        content = f"The approval request expired: {action.summary}. No action was executed."
    else:
        content = f"Action status: {action.status}. {action.summary}."

    message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=content,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


@router.post("/{action_id}/approve", response_model=PendingActionDecisionResponse, dependencies=[Depends(require_csrf)])
def approve_action(action_id: uuid.UUID, db: DbSession, current_user: CurrentUser):
    action = approve_and_execute_pending_action(db, current_user.id, action_id)
    if action.status == "executed":
        message = f"Action completed successfully: {action.summary}."
    elif action.status == "failed":
        message = f"The approved action failed: {action.summary}. The external provider did not confirm success."
    else:
        message = f"Action status is {action.status}: {action.summary}."
    assistant_message = _assistant_result_message(db, current_user.id, action)
    return {"action": action, "message": message, "assistant_message": assistant_message}


@router.post("/{action_id}/deny", response_model=PendingActionDecisionResponse, dependencies=[Depends(require_csrf)])
def deny_action(action_id: uuid.UUID, db: DbSession, current_user: CurrentUser):
    action = deny_pending_action(db, current_user.id, action_id)
    message = f"Action denied: {action.summary}. No external change was made."
    assistant_message = _assistant_result_message(db, current_user.id, action)
    return {"action": action, "message": message, "assistant_message": assistant_message}
