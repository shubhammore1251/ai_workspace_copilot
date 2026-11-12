"""Provider-independent LLM invocation and usage tracking interfaces."""

from typing import Any

from app.llm.usage import UsageContext, record_usage


def create_chat_model(**kwargs: Any):
    """Lazily construct a tracked chat model without eager provider imports."""
    from app.llm.client import create_chat_model as _create_chat_model

    return _create_chat_model(**kwargs)


__all__ = ["UsageContext", "create_chat_model", "record_usage"]
