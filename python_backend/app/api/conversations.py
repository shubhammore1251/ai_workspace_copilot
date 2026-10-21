import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models import User
from app.schemas.conversations import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    MessageCreate,
    MessageListResponse,
    MessageResponse,
)
from app.services.conversation_service import (
    add_user_message,
    create_conversation,
    delete_conversation,
    get_conversation,
    list_conversations,
    list_messages,
)

from app.services.chat_service import process_chat_message
from app.schemas.conversations import ChatTurnResponse
from app.schemas.files import FileMetadataResponse
from app.models.file_record import FileRecord

from app.api.files import get_owned_conversation


router = APIRouter(prefix="/conversations", tags=["Conversations"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_conversation_endpoint(
    payload: ConversationCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    return create_conversation(db, current_user.id, payload.title)


@router.get("", response_model=ConversationListResponse)
def list_conversations_endpoint(
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    items, total = list_conversations(
        db, current_user.id, limit=limit, offset=offset
    )
    return {"items": items, "total": total}


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
)
def get_conversation_endpoint(
    conversation_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    return get_conversation(
        db,
        current_user.id,
        conversation_id,
        include_messages=True,
    )


@router.get(
    "/{conversation_id}/files",
    response_model=list[FileMetadataResponse],
)
def list_conversation_files(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_owned_conversation(db, conversation_id, user.id)

    return db.scalars(
        select(FileRecord).where(
            FileRecord.user_id == user.id,
            FileRecord.conversation_id == conversation_id,
            FileRecord.deletion_status == "active",
        )
    ).all()


@router.get(
    "/{conversation_id}/messages",
    response_model=MessageListResponse,
)
def list_messages_endpoint(
    conversation_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    items, total = list_messages(
        db,
        current_user.id,
        conversation_id,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total}


@router.post(
    "/{conversation_id}/messages",
    response_model=ChatTurnResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
def add_message_endpoint(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    user_message, assistant_message, citations, execution = process_chat_message(
        db=db,
        user_id=current_user.id,
        conversation_id=conversation_id,
        content=payload.content,
    )

    return {
        "user_message": user_message,
        "assistant_message": assistant_message,
        "citations": citations,
        "execution": execution,
    }


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_conversation_endpoint(
    conversation_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    delete_conversation(db, current_user.id, conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
