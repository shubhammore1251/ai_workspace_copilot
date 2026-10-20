from __future__ import annotations

import re
import uuid

from sqlalchemy.orm import Session

from app.agents.knowledge.nodes import retrieve_documents
from app.core.config import settings
from tools.web_search import search_web
from tools.web_scraper import scrape_public_page

URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
WEB_INTENT = re.compile(
    r"\b(web|internet|online|latest|current|recent|search the web|look up online|news)\b",
    re.IGNORECASE,
)
SCRAPE_INTENT = re.compile(
    r"\b(read|summari[sz]e|scrape|extract|open|review)\b",
    re.IGNORECASE,
)


def run_knowledge_agent(db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID, query: str) -> dict:
    """Combine user-scoped workspace retrieval with optional public-web evidence."""
    retrieval = retrieve_documents({"db": db, "user_id": user_id, "conversation_id": conversation_id, "query": query})["retrieval"]
    web_results: list[dict[str, str]] = []
    web_error = None
    urls = URL_PATTERN.findall(query)

    if urls and SCRAPE_INTENT.search(query):
        try:
            web_results.append(scrape_public_page(urls[0].rstrip(".,);")))
        except Exception as exc:
            web_error = str(exc)[:300]
    elif WEB_INTENT.search(query):
        if not settings.tavily_api_key.strip():
            web_error = "Public web search is not configured; set TAVILY_API_KEY."
        else:
            try:
                web_results = search_web(query)
            except Exception as exc:
                web_error = str(exc)[:300]

    if web_results:
        sources = list(retrieval.get("sources", []))
        web_context: list[str] = []
        for item in web_results:
            label = f"Web: {item.get('title', 'Untitled')} ({item.get('url', '')})"
            web_context.append(f"[{label}]\n{item.get('content', '')}")
            sources.append({"source": label, "url": item.get("url"), "title": item.get("title")})
        existing_context = retrieval.get("context", "").strip()
        retrieval["context"] = "\n\n".join(
            part for part in (existing_context, "\n\n".join(web_context)) if part
        )[:24000]
        retrieval["sources"] = sources
        retrieval["web_results"] = web_results
    if web_error:
        retrieval["web_search_error"] = web_error
    return retrieval
