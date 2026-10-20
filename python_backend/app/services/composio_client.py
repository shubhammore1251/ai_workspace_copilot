from functools import lru_cache

from app.core.config import settings


@lru_cache(maxsize=1)
def get_composio_client():
    if not settings.composio_api_key:
        raise RuntimeError("Composio API key is not configured")
    try:
        from composio import Composio
        from composio_langchain import LangchainProvider
    except ImportError as exc:
        raise RuntimeError("Composio and composio-langchain packages must be installed") from exc
    # LangChain wrappers allow the action agent to bind and invoke discovered tools.
    # The same client still exposes connected_accounts for the OAuth endpoints.
    return Composio(api_key=settings.composio_api_key, provider=LangchainProvider())