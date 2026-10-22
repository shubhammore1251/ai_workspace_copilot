import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.agents.schemas import SupervisorDecision, SupervisorReview
from app.core.config import settings

logger = logging.getLogger(__name__)

ROUTER_PROMPT = """
You route requests for AI Workspace Copilot.

Choose knowledge when the user asks about uploaded documents,
their contents, or evidence from their workspace. Also choose knowledge
for explicit public-web searches, current/recent information, or reading
a user-supplied public URL. If web search is not configured, do not claim
that an online search was performed.

Choose data_analyst when the user asks to analyze, summarize, compare, aggregate,
or calculate from CSV/XLSX data, native DOCX tables, or clearly delimited
tables extracted from PDFs/images. Also choose data_analyst when the user asks
to export analyzed workspace data or create a report, spreadsheet, chart, or
basic Excel dashboard from an uploaded dataset. If the output format is missing,
the Data Analyst should ask one concise clarification before generating files.

Choose tools_actions when the user asks to use connected Gmail, Drive, or
Sheets capabilities, including searching/reading messages or files and
creating/updating/sending external content. Read calls may execute without
approval; writes must be persisted and approved before execution. Do not treat a question about how to do
something as a request to execute it.

Choose general for ordinary conversation, explanations, coding
questions, and general knowledge that do not need workspace data.

Before routing, classify intent, required evidence, requested output, and whether a specialist is necessary. Select the narrowest capable agent. If ambiguity changes the action or deliverable, prefer clarification over assumption. If the request clearly needs uploaded-file analysis, prefer data_analyst over knowledge. Do not claim that an integration exists or that an action has been performed.
"""


def route_request(state: dict) -> dict:
    query = str(state.get("query", "")).strip()
    recent_context = str(state.get("recent_conversation_context", ""))
    attachment_intent = re.search(
        r"\b(?:attached|uploaded)\b.{0,100}\b(?:file|dataset|document|spreadsheet)\b"
        r"|\b(?:file|dataset|document|spreadsheet)\b.{0,100}\b(?:attached|uploaded)\b"
        r"|\bfile\s+in\s+this\s+conversation\b",
        query, re.IGNORECASE | re.DOTALL,
    )
    inspection_intent = re.search(
        r"\b(check|inspect|read|review|analy[sz]e|summari[sz]e|look at|use|process)\b",
        query, re.IGNORECASE,
    )
    prior_attachment_request = re.search(
        r"\b(?:attached|uploaded)\b.{0,100}\b(?:file|dataset|document|spreadsheet)\b"
        r"|\b(?:file|dataset|document|spreadsheet)\b.{0,100}\b(?:attached|uploaded)\b"
        r"|\bfile\s+in\s+this\s+conversation\b",
        recent_context, re.IGNORECASE | re.DOTALL,
    )
    follow_up_intent = re.search(
        r"\b(try again|again now|retry|do that|check again|look again|can you try|please try|continue|go ahead)\b",
        query, re.IGNORECASE,
    )
    if (attachment_intent and inspection_intent) or (prior_attachment_request and follow_up_intent):
        return {
            "route": "data_analyst",
            "execution_trace": [{
                "type": "routing",
                "agent": "supervisor",
                "selected_route": "data_analyst",
                "status": "completed",
                "reason": "explicit_conversation_attachment_inspection" if attachment_intent else "attachment_inspection_follow_up",
            }],
        }

    if not settings.openai_api_key.strip():
        logger.error(
            "Supervisor routing unavailable: OpenAI API key is not configured"
        )
        return {
            "route": "general",
            "execution_trace": [{
                "type": "routing",
                "agent": "supervisor",
                "selected_route": "general",
                "status": "fallback",
                "reason": "openai_api_key_missing",
            }],
        }

    try:
        router = ChatOpenAI(
            model=settings.open_ai_model,
            api_key=settings.openai_api_key,
            reasoning_effort="medium",
            timeout=60,
            max_retries=2,
        ).with_structured_output(SupervisorDecision)

        decision = router.invoke([
            SystemMessage(content=ROUTER_PROMPT),
            HumanMessage(content=state["query"]),
        ])

        return {
            "route": decision.route,
            "execution_trace": [{
                "type": "routing",
                "agent": "supervisor",
                "selected_route": decision.route,
                "status": "completed",
            }],
        }

    except Exception as exc:
        logger.exception(
            "Supervisor routing failed; using general response fallback"
        )
        return {
            "route": "general",
            "execution_trace": [{
                "type": "routing",
                "agent": "supervisor",
                "selected_route": "general",
                "status": "fallback",
                "reason": type(exc).__name__,
            }],
        }


REVIEW_PROMPT = """
You are reviewing a specialist result for AI Workspace Copilot.
Choose a single complementary handoff only when the original request
clearly requires both workspace evidence and structured data analysis.
Use knowledge for document evidence and data_analyst for CSV/XLSX or
clearly delimited tables from supported documents/images. Review whether the
specialist result satisfies the user's requested operation and deliverable;
request a complementary specialist only when it is necessary and available.
Do not hand off merely to improve wording or repeat calculations. Otherwise
choose done. Never route to tools_actions during review, never repeat a specialist
already visited, and do not re-execute tool/action requests.
"""

def review_specialist_result(state: dict) -> dict:
    """Choose at most one bounded complementary specialist handoff."""
    event = {
        "type": "specialist_review",
        "agent": "supervisor",
        "status": "completed",
    }

    if state.get("handoff_count", 0) >= 2:
        return {
            "next_route": "done",
            "execution_trace": [{
                **event,
                "decision": "done",
                "reason": "handoff_limit_reached",
            }],
        }

    visited = state.get("visited_agents", [])

    if "knowledge" in visited and "data_analyst" in visited:
        return {
            "next_route": "done",
            "execution_trace": [{
                **event,
                "decision": "done",
                "reason": "both_specialists_visited",
            }],
        }

    if not settings.openai_api_key.strip():
        return {
            "next_route": "done",
            "execution_trace": [{
                **event,
                "decision": "done",
                "reason": "openai_api_key_missing",
            }],
        }

    try:
        reviewer = ChatOpenAI(
            model=settings.open_ai_model,
            api_key=settings.openai_api_key,
            reasoning_effort="medium",
            timeout=60,
            max_retries=2,
        ).with_structured_output(SupervisorReview)

        summary = {
            "query": str(state.get("query", ""))[:3000],
            "last_route": state.get("route"),
            "visited_agents": visited,
            "latest_result": state.get("agent_result", {}),
        }

        decision = reviewer.invoke([
            SystemMessage(content=REVIEW_PROMPT),
            HumanMessage(content=str(summary)[:8000]),
        ])

        route = decision.next_route

        if route in visited or route not in {
            "knowledge",
            "data_analyst",
            "done",
        }:
            return {
                "next_route": "done",
                "execution_trace": [{
                    **event,
                    "decision": "done",
                    "reason": "invalid_or_already_visited_route",
                }],
            }

        if route != "done":
            return {
                "next_route": route,
                "handoff_count": state.get("handoff_count", 0) + 1,
                "execution_trace": [{
                    **event,
                    "decision": route,
                }],
            }

        return {
            "next_route": "done",
            "execution_trace": [{
                **event,
                "decision": "done",
            }],
        }

    except Exception as exc:
        logger.exception(
            "Supervisor review failed; ending workflow safely"
        )
        return {
            "next_route": "done",
            "execution_trace": [{
                **event,
                "status": "failed",
                "decision": "done",
                "reason": type(exc).__name__,
            }],
        }
