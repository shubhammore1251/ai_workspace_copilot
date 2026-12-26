"""Shared Composio client initialization."""

from functools import lru_cache
from types import SimpleNamespace

from app.core.config import settings


COMPOSIO_TOOLKITS = ("gmail", "slack", "trello", "zendesk")


def _create_client(*, provider=None):
    if not settings.composio_api_key.strip():
        raise RuntimeError("Composio API key is not configured")

    from composio import Composio

    kwargs = {
        "api_key": settings.composio_api_key,
        "toolkit_versions": {toolkit: "latest" for toolkit in COMPOSIO_TOOLKITS},
    }
    if provider is not None:
        kwargs["provider"] = provider
    return Composio(**kwargs)


@lru_cache(maxsize=1)
def get_composio_client():
    """Create the cached LangChain tool client used by agent execution."""
    try:
        from composio_langchain import LangchainProvider
    except ImportError as exc:
        raise RuntimeError(
            "Composio and composio-langchain packages must be installed"
        ) from exc

    return _create_client(provider=LangchainProvider())


@lru_cache(maxsize=1)
def get_composio_schema_client():
    """Return provider-native schemas without LangChain schema conversion.

    API discovery needs the original Composio JSON Schema. The LangChain
    provider can reject otherwise valid schemas while converting them into
    Pydantic models. This client is schema-only; execution still uses the
    account-scoped Composio execution path.
    """
    return _create_client()


def get_tools(client, composio_user_id: str, **filters):
    """``client.tools.get`` with a fallback for schemas LangChain cannot convert.

    Composio's LangChain provider raises ``ValueError`` for some Gmail and
    HubSpot schemas, and one such tool fails the whole batch. In that case the
    original JSON Schemas are returned instead; LangChain's ``StructuredTool``
    accepts them directly as ``args_schema``.
    """
    try:
        return client.tools.get(composio_user_id, **filters)
    except ValueError as exc:
        if "Unsupported JSON Schema" not in str(exc):
            raise
    return [
        SimpleNamespace(
            name=tool.slug,
            slug=tool.slug,
            description=tool.description,
            input_parameters=tool.input_parameters,
            args_schema=tool.input_parameters,
        )
        for tool in client.tools.get_raw_composio_tools(**filters)
    ]
