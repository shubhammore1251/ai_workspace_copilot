
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Conversation, Message


def create_conversation(
    db: Session,
    user_id: uuid.UUID,
    title: str,
) -> Conversation:
    conversation = Conversation(user_id=user_id, title=title)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def list_conversations(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Conversation], int]:
    total = db.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.user_id == user_id)
    ) or 0

    items = list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return items, total


def get_conversation(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    include_messages: bool = False,
) -> Conversation:
    statement = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
    )

    if include_messages:
        statement = statement.options(selectinload(Conversation.messages))

    conversation = db.scalar(statement)

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    return conversation


def list_messages(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Message], int]:
    get_conversation(db, user_id, conversation_id)

    total = db.scalar(
        select(func.count())
        .select_from(Message)
        .where(Message.conversation_id == conversation_id)
    ) or 0

    items = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return items, total


def add_user_message(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    content: str,
) -> Message:
    conversation = get_conversation(db, user_id, conversation_id)

    message = Message(
        conversation_id=conversation.id,
        role="user",
        content=content,
    )
    conversation.updated_at = datetime.now(timezone.utc)

    # Set a useful title from the first message if the user has not
    # supplied a custom conversation title.
    if conversation.title == "New conversation":
        conversation.title = content[:197] + "..." if len(content) > 200 else content

    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def delete_conversation(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> None:
    conversation = get_conversation(db, user_id, conversation_id)
    db.delete(conversation)
    db.commit()
