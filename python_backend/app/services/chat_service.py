import logging
import uuid

from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Message
from app.services.conversation_service import (
    add_user_message,
    get_conversation,
)

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 20

SYSTEM_PROMPT = """
You are the AI assistant for AI Workspace Copilot.

Answer the user's latest message directly and accurately.
Treat the latest user message as the primary request.

Use earlier conversation messages only when they provide context
that is relevant to the latest request, such as a clear follow-up
or a previously established requirement.

Do not continue an earlier topic merely because it appears in the
conversation history. Do not introduce unrelated earlier requests
into your answer.

Follow the requested format, length, and level of detail.
Do not claim to have accessed files, external services, or tools
unless their results are actually provided to you.
If you lack necessary information, say so.
"""


def process_chat_message(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    content: str,
) -> tuple[Message, Message]:
    # Validate ownership before accessing or modifying conversation data.
    get_conversation(db, user_id, conversation_id)

    if not settings.openai_api_key.strip():
        raise HTTPException(
            status_code=503,
            detail="AI service is not configured. Set OPENAI_API_KEY.",
        )

    # Persist the user's message using the existing service.
    user_message = add_user_message(
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
        content=content,
    )

    # Fetch recent messages, newest first.
    recent_messages = list(
        db.scalars(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.role.in_(["user", "assistant"]),
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(MAX_HISTORY_MESSAGES)
        ).all()
    )

    # Restore chronological order for the LLM.
    recent_messages.reverse()

    llm_messages = [SystemMessage(content=SYSTEM_PROMPT)]

    for message in recent_messages:
        if message.role == "user":
            llm_messages.append(HumanMessage(content=message.content))
        elif message.role == "assistant":
            llm_messages.append(AIMessage(content=message.content))

    try:
        llm = ChatOpenAI(
            model=settings.open_ai_model,
            api_key=settings.openai_api_key,
            reasoning_effort="low",
            timeout=30,
            max_retries=1,
        )
        result = llm.invoke(llm_messages)
        answer = result.content

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("The model returned an empty or non-text response.")

    except Exception as exc:
        logger.exception("AI chat generation failed")
        raise HTTPException(
            status_code=502,
            detail="The AI service could not generate a response. Your message was saved; you can retry.",
        ) from exc

    assistant_message = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=answer.strip(),
    )

    try:
        db.add(assistant_message)
        db.commit()
        db.refresh(assistant_message)
    except Exception:
        db.rollback()
        logger.exception("Failed to persist the assistant message")
        raise HTTPException(
            status_code=500,
            detail="The response was generated, but could not be saved.",
        )

    return user_message, assistant_message
