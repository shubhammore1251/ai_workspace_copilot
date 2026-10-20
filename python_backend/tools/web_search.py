"""Bounded Tavily web search for the Knowledge Agent."""

from app.core.config import settings

MAX_QUERY_CHARS = 400
MAX_RESULTS = 5
MAX_CONTENT_CHARS = 2500


def search_web(query: str, *, max_results: int = MAX_RESULTS) -> list[dict[str, str]]:
    """Search public web pages and return bounded, citation-ready results."""
    if not settings.tavily_api_key.strip():
        raise RuntimeError("Web search is not configured (TAVILY_API_KEY is missing).")
    cleaned_query = " ".join(query.split())[:MAX_QUERY_CHARS]
    if not cleaned_query:
        raise ValueError("Search query must not be empty.")

    try:
        from tavily import TavilyClient
    except ImportError as exc:
        raise RuntimeError("The tavily-python package is not installed.") from exc

    client = TavilyClient(api_key=settings.tavily_api_key)
    response = client.search(
        query=cleaned_query,
        max_results=max(1, min(int(max_results), MAX_RESULTS)),
        search_depth="basic",
        include_answer=False,
        include_raw_content=False,
    )
    results = []
    for item in response.get("results", [])[:MAX_RESULTS]:
        url = item.get("url")
        title = item.get("title")
        content = item.get("content")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            continue
        results.append({
            "title": str(title or "Untitled result")[:300],
            "url": url[:2000],
            "content": str(content or "")[:MAX_CONTENT_CHARS],
        })
    return results