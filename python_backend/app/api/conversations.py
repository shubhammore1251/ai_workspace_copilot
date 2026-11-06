import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, or_, select

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models import AgentExecution, Conversation, Message, User
from app.schemas.conversations import (
    ConversationCreate,
    ConversationTitleUpdate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    ChatExecutionAcceptedResponse,
    ChatExecutionStatusResponse,
    ChatExecutionListResponse,
)
from app.services.conversation_service import (
    create_conversation,
    delete_conversation,
    get_conversation,
    list_conversations,
)

from celery import chain

from app.workers.tasks import ingest_document, process_chat_execution
from app.schemas.files import FileMetadataResponse
from app.models.file_record import FileRecord
from app.models.connector_connection import ConnectorConnection

from app.api.files import get_owned_conversation, serialize_file_record


router = APIRouter(prefix="/conversations", tags=["Conversations"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def _message_payloads(
    db: Session, messages, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> list[dict]:
    """Attach files/artifacts from file_records to each message in a conversation."""
    messages = list(messages)
    if not messages:
        return []
    message_ids = [message.id for message in messages]
    records = list(
        db.scalars(
            select(FileRecord)
            .where(
                FileRecord.user_id == user_id,
                FileRecord.conversation_id == conversation_id,
                FileRecord.message_id.in_(message_ids),
                FileRecord.deletion_status == "active",
            )
            .order_by(FileRecord.created_at.asc(), FileRecord.id.asc())
        ).all()
    )
    by_message: dict[uuid.UUID, list[dict]] = {}
    for record in records:
        by_message.setdefault(record.message_id, []).append(
            serialize_file_record(record)
        )
    result = []
    for message in messages:
        payload = MessageResponse.model_validate(message).model_dump(mode="python")
        attached = by_message.get(message.id, [])
        payload["files"] = attached
        payload["artifacts"] = [
            item for item in attached if item.get("file_role") == "generated_artifact"
        ]
        result.append(payload)
    return result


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
    items, total = list_conversations(db, current_user.id, limit=limit, offset=offset)
    return {"items": items, "total": total}


@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
    dependencies=[Depends(require_csrf)],
)
def update_conversation_title_endpoint(
    conversation_id: uuid.UUID,
    payload: ConversationTitleUpdate,
    db: DbSession,
    current_user: CurrentUser,
):
    conversation = get_conversation(db, current_user.id, conversation_id)
    conversation.title = payload.title
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
)
def get_conversation_endpoint(
    conversation_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    conversation = get_conversation(
        db, current_user.id, conversation_id, include_messages=True
    )
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": _message_payloads(
            db, conversation.messages, current_user.id, conversation_id
        ),
    }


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

    records = db.scalars(
        select(FileRecord)
        .where(
            FileRecord.user_id == user.id,
            FileRecord.conversation_id == conversation_id,
            FileRecord.deletion_status == "active",
        )
        .order_by(FileRecord.created_at.asc(), FileRecord.id.asc())
    ).all()
    return [serialize_file_record(record) for record in records]


@router.get("/{conversation_id}/messages")
def list_messages_endpoint(
    conversation_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=100),
    before: uuid.UUID | None = Query(default=None),
):
    # Cursor pagination is stable while new messages are appended. The cursor
    # identifies the oldest message from the previous page.
    get_conversation(db, current_user.id, conversation_id)
    statement = select(Message).where(Message.conversation_id == conversation_id)

    if before is not None:
        cursor_message = db.scalar(
            select(Message).where(
                Message.id == before,
                Message.conversation_id == conversation_id,
            )
        )
        if cursor_message is None:
            raise HTTPException(status_code=400, detail="Invalid message cursor")
        statement = statement.where(
            or_(
                Message.created_at < cursor_message.created_at,
                and_(
                    Message.created_at == cursor_message.created_at,
                    Message.id < cursor_message.id,
                ),
            )
        )

    rows = list(
        db.scalars(
            statement.order_by(Message.created_at.desc(), Message.id.desc()).limit(
                limit + 1
            )
        ).all()
    )
    has_more = len(rows) > limit
    page = list(reversed(rows[:limit]))
    next_cursor = str(page[0].id) if has_more and page else None
    return {
        "success": True,
        "data": _message_payloads(db, page, current_user.id, conversation_id),
        "error": None,
        "meta": {
            "pagination": {
                "limit": limit,
                "has_more": has_more,
                "next_cursor": next_cursor,
                "previous_cursor": None,
            }
        },
        "status_code": 200,
    }


@router.post(
    "/{conversation_id}/messages",
    response_model=ChatExecutionAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_csrf)],
)
def add_message_endpoint(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    # Serialize submissions per conversation so concurrent messages cannot
    # start competing agent runs against the same conversation history.
    conversation = db.scalar(
        select(Conversation)
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .with_for_update()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    active_execution = db.scalar(
        select(AgentExecution.id)
        .where(
            AgentExecution.conversation_id == conversation_id,
            AgentExecution.status.in_(["queued", "running"]),
        )
        .limit(1)
    )
    if active_execution is not None:
        raise HTTPException(
            status_code=409,
            detail="A response is already being generated for this conversation.",
        )

    if payload.selected_connection_id:
        selected_connection = db.scalar(
            select(ConnectorConnection).where(
                ConnectorConnection.id == payload.selected_connection_id,
                ConnectorConnection.user_id == current_user.id,
                ConnectorConnection.purpose == "general",
                ConnectorConnection.status == "connected",
                ConnectorConnection.connected_account_id.is_not(None),
            )
        )
        if selected_connection is None:
            raise HTTPException(status_code=409, detail="The selected integration is not connected or is unavailable.")

    user_message = Message(
        conversation_id=conversation_id,
        role="user",
        content=payload.content,
        tool_selection=(
            {"connection_id": str(payload.selected_connection_id), "action_name": payload.selected_action_name}
            if payload.selected_connection_id and payload.selected_action_name else None
        ),
    )
    conversation.updated_at = datetime.now(timezone.utc)

    db.add(user_message)
    db.flush()

    # Attach only explicitly supplied staged uploads to this exact message.
    # This avoids accidentally associating files from a previous/parallel turn.
    attached_files: list[FileRecord] = []
    if payload.file_ids:
        if len(set(payload.file_ids)) != len(payload.file_ids):
            raise HTTPException(status_code=422, detail="Duplicate file IDs are not allowed")
        attached_files = list(
            db.scalars(
                select(FileRecord)
                .where(
                    FileRecord.id.in_(payload.file_ids),
                    FileRecord.user_id == current_user.id,
                    FileRecord.conversation_id == conversation_id,
                    FileRecord.file_role == "upload",
                    FileRecord.message_id.is_(None),
                    FileRecord.deletion_status == "active",
                )
                .with_for_update()
            ).all()
        )
        if {record.id for record in attached_files} != set(payload.file_ids):
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail="One or more uploaded files are unavailable for this conversation",
            )
        for record in attached_files:
            record.message_id = user_message.id

    execution = AgentExecution(
        user_id=current_user.id,
        conversation_id=conversation_id,
        user_message_id=user_message.id,
        status="queued",
    )
    execution.celery_task_id = str(execution.id)
    db.add(execution)
    db.commit()
    db.refresh(user_message)
    db.refresh(execution)

    try:
        # Ingest attached documents before running the chat agent so the
        # conversation retrieval step can see their completed chunks.
        task_signatures = [
            ingest_document.si(str(record.id), str(current_user.id))
            for record in attached_files
        ]
        task_signatures.append(
            process_chat_execution.si(
                str(execution.id),
                str(payload.selected_connection_id) if payload.selected_connection_id else None,
                payload.selected_action_name,
            )
        )
        chain(*task_signatures).apply_async(task_id=str(execution.id))
    except Exception as exc:
        db.rollback()
        failed = db.get(AgentExecution, execution.id)
        if failed is not None:
            failed.status = "failed"
            failed.error_message = (
                "The background worker could not be reached. Please retry."
            )
            failed.completed_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(failed)
            execution = failed
        else:
            raise HTTPException(
                status_code=503,
                detail="Could not queue the chat request. Please retry.",
            ) from exc

    return {
        "execution_id": execution.id,
        "conversation_id": conversation.id,
        "status": execution.status,
        "user_message": _message_payloads(
            db, [user_message], current_user.id, conversation_id
        )[0],
        "created_at": execution.created_at,
    }


@router.get(
    "/{conversation_id}/executions",
    response_model=ChatExecutionListResponse,
)
def list_chat_executions_endpoint(
    conversation_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    get_conversation(db, current_user.id, conversation_id)
    statement = select(AgentExecution).where(
        AgentExecution.user_id == current_user.id,
        AgentExecution.conversation_id == conversation_id,
    )
    total = (
        db.scalar(
            select(func.count())
            .select_from(AgentExecution)
            .where(
                AgentExecution.user_id == current_user.id,
                AgentExecution.conversation_id == conversation_id,
            )
        )
        or 0
    )
    executions = list(
        db.scalars(
            statement.order_by(
                AgentExecution.created_at.desc(),
                AgentExecution.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        ).all()
    )

    items = []
    for item in executions:
        user_message = db.get(Message, item.user_message_id)
        assistant_message = (
            db.get(Message, item.assistant_message_id)
            if item.assistant_message_id
            else None
        )
        items.append(
            {
                "execution_id": item.id,
                "conversation_id": item.conversation_id,
                "status": item.status,
                "user_message": _message_payloads(
                    db, [user_message], current_user.id, conversation_id
                )[0],
                "assistant_message": (
                    _message_payloads(
                        db, [assistant_message], current_user.id, conversation_id
                    )[0]
                    if assistant_message
                    else None
                ),
                "citations": item.citations or [],
                "execution": item.execution_metadata,
                "error": item.error_message,
                "created_at": item.created_at,
                "started_at": item.started_at,
                "completed_at": item.completed_at,
            }
        )

    return {"items": items, "total": total}


@router.get(
    "/{conversation_id}/executions/{execution_id}",
    response_model=ChatExecutionStatusResponse,
)
def get_chat_execution_endpoint(
    conversation_id: uuid.UUID,
    execution_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    get_conversation(db, current_user.id, conversation_id)
    execution = db.scalar(
        select(AgentExecution).where(
            AgentExecution.id == execution_id,
            AgentExecution.user_id == current_user.id,
            AgentExecution.conversation_id == conversation_id,
        )
    )
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")

    user_message = db.get(Message, execution.user_message_id)
    assistant_message = (
        db.get(Message, execution.assistant_message_id)
        if execution.assistant_message_id
        else None
    )
    return {
        "execution_id": execution.id,
        "conversation_id": execution.conversation_id,
        "status": execution.status,
        "user_message": _message_payloads(
            db, [user_message], current_user.id, conversation_id
        )[0],
        "assistant_message": (
            _message_payloads(
                db, [assistant_message], current_user.id, conversation_id
            )[0]
            if assistant_message
            else None
        ),
        "citations": execution.citations or [],
        "execution": execution.execution_metadata,
        "error": execution.error_message,
        "created_at": execution.created_at,
        "started_at": execution.started_at,
        "completed_at": execution.completed_at,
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
