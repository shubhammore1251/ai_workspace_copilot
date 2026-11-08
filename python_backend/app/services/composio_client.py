
"""Shared Composio client initialization."""

from functools import lru_cache

from app.core.config import settings


COMPOSIO_TOOLKITS = ("gmail", "slack", "trello", "zendesk")


@lru_cache(maxsize=1)
def get_composio_client():
    """Create a cached Composio client with agent-oriented toolkit versions."""
    if not settings.composio_api_key.strip():
        raise RuntimeError("Composio API key is not configured")

    try:
        from composio import Composio
        from composio_langchain import LangchainProvider
    except ImportError as exc:
        raise RuntimeError(
            "Composio and composio-langchain packages must be installed"
        ) from exc

    return Composio(
        api_key=settings.composio_api_key,
        provider=LangchainProvider(),
        toolkit_versions={
            toolkit: "latest" for toolkit in COMPOSIO_TOOLKITS
        },
    )
