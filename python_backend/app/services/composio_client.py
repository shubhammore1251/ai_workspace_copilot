from functools import lru_cache

from composio import Composio

from app.core.config import settings

@lru_cache(maxsize=1)
def get_composio_client() -> Composio:
    if not settings.composio_api_key:
        raise RuntimeError("Composio API key is not configured")

    return Composio(api_key=settings.composio_api_key)