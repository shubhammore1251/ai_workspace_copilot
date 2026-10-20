"""Bounded Tavily search for public-web evidence."""
from app.core.config import settings

MAX_QUERY_CHARS = 400
MAX_RESULTS = 5
MAX_CONTENT_CHARS = 2500


def search_web(query: str, *, max_results: int = MAX_RESULTS) -> list[dict[str, str]]:
    if not settings.tavily_api_key.strip():
        raise RuntimeError("Web search is not configured (TAVILY_API_KEY is missing).")
    cleaned_query = " ".join(query.split())[:MAX_QUERY_CHARS]
    if not cleaned_query:
        raise ValueError("Search query must not be empty.")
    try:
        from tavily import TavilyClient
    except ImportError as exc:
        raise RuntimeError("The tavily-python package is not installed.") from exc
    response = TavilyClient(api_key=settings.tavily_api_key).search(
        query=cleaned_query,
        max_results=max(1, min(int(max_results), MAX_RESULTS)),
        search_depth="basic",
        include_answer=False,
        include_raw_content=False,
    )
    results: list[dict[str, str]] = []
    for item in response.get("results", [])[:MAX_RESULTS]:
        url = item.get("url")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            continue
        results.append({
            "title": str(item.get("title") or "Untitled result")[:300],
            "url": url[:2000],
            "content": str(item.get("content") or "")[:MAX_CONTENT_CHARS],
        })
    return results