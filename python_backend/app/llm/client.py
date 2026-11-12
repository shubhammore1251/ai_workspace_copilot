from __future__ import annotations

from typing import Any

from app.llm.callbacks import LLMUsageCallbackHandler
from app.llm.usage import UsageContext


def create_chat_model(
    *,
    model: str,
    context: UsageContext,
    provider: str = "openai",
    **kwargs: Any,
):
    """Create a LangChain chat model with automatic per-invocation usage tracking."""
    if provider != "openai":
        raise ValueError(f"Unsupported LLM provider: {provider}")
    from langchain_openai import ChatOpenAI

    callbacks = list(kwargs.pop("callbacks", None) or [])
    callbacks.append(
        LLMUsageCallbackHandler(context=context, provider=provider, model=model)
    )
    return ChatOpenAI(model=model, callbacks=callbacks, **kwargs)
