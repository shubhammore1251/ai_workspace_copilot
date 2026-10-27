import uuid
import logging
from time import perf_counter
from typing import Any

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.agents.knowledge.agent import run_knowledge_agent
from app.agents.state import AgentState
from app.agents.supervisor.nodes import review_specialist_result, route_request
from app.agents.tools_agent.nodes import prepare_action
from app.models.conversation import Message
from app.agents.support_resolution.graph import run_support_resolution
from app.core.execution_logging import execution_log_context, log_execution_event



logger = logging.getLogger(__name__)

def _empty_retrieval(query: str) -> dict:
    return {"query": query, "results": [], "context": "", "sources": [], "retrieval": []}


def _record(
    state: AgentState,
    route: str,
    result: dict,
    retrieval: dict | None = None,
) -> dict:
    previous_results = list(state.get("agent_results", []))
    previous_retrievals = list(state.get("retrievals", []))
    visited = list(state.get("visited_agents", []))

    if route not in visited:
        visited.append(route)

    retrieval = retrieval or _empty_retrieval(state["query"])

    # Store the agent name alongside its result.
    recorded_result = {
        **result,
        "agent": route,
    }

    previous_results.append(recorded_result)
    previous_retrievals.append(retrieval)

    data = result.get("data", {})
    operation = data.get("operation") if isinstance(data, dict) else None

    event = {
        "type": "agent_completed",
        "agent": route,
        "status": result.get("status", "unknown"),
    }


    if operation:
        event["operation"] = operation

    diagnostics = data.get("diagnostics", {}) if isinstance(data, dict) else {}
    if isinstance(diagnostics, dict):
        event["model_calls"] = int(diagnostics.get("model_calls", 0) or 0)
        if diagnostics.get("total_elapsed_ms") is not None:
            event["agent_elapsed_ms"] = diagnostics["total_elapsed_ms"]
        if diagnostics:
            event["diagnostics"] = diagnostics

    if result.get("status") == "failed":
        event["error_code"] = result.get("error_code", "unknown_error")

    log_execution_event(
        "agent_completed",
        user_id=state.get("user_id"),
        conversation_id=state.get("conversation_id"),
        ticket_id=getattr(state.get("support_ticket"), "id", None),
        workflow="ticket" if state.get("workflow_type") == "support_ticket" else "conversation",
        status="failed" if result.get("status") == "failed" else "completed",
        agent=route,
        elapsed_ms=(data.get("diagnostics", {}).get("total_elapsed_ms") if isinstance(data, dict) and isinstance(data.get("diagnostics"), dict) else None),
        details={"operation": operation, "result_count": data.get("result_count"), "web_result_count": data.get("web_result_count"), "error_code": result.get("error_code")},
    )

    return {
        "route": route,
        "agent_result": result,
        "retrieval": retrieval,
        "visited_agents": visited,
        "agent_results": previous_results,
        "retrievals": previous_retrievals,
        "execution_trace": [event],
    }


def retrieve_for_knowledge_agent(state: AgentState) -> dict:
    retrieval = run_knowledge_agent(db=state["db"], user_id=state["user_id"], conversation_id=state["conversation_id"], query=state["query"])
    result = {
        "status": "completed",
        "summary": "Retrieved workspace evidence and any configured public-web evidence.",
        "data": {
            "result_count": len(retrieval.get("results", [])),
            "web_result_count": len(retrieval.get("web_results", [])),
            "diagnostics": retrieval.get("knowledge_diagnostics", {}),
            "evidence_plan": retrieval.get("evidence_plan", {}),
        },
        "citations": retrieval.get("sources", []),
        "artifacts": [],
        "error": retrieval.get("web_search_error"),
    }
    return _record(state, "knowledge", result, retrieval)


def run_general_response(state: AgentState) -> dict:
    if state.get("answer_general") or state.get("route") in {"general", "out_of_scope"}:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_openai import ChatOpenAI
        from app.core.config import settings

        if not settings.openai_api_key.strip():
            result = {
                "status": "failed", "summary": "The AI service is not configured.",
                "data": {}, "citations": [], "artifacts": [],
                "error": "openai_api_key_missing",
            }
        else:
            try:
                response = ChatOpenAI(
                    model=settings.open_ai_model,
                    api_key=settings.openai_api_key,
                    reasoning_effort="medium", 
                    timeout=settings.openai_model_timeout,
                    max_retries=2,
                ).invoke([
                    SystemMessage(content=(
                        "You are AI Workspace Copilot. Answer the user's request directly. "
                        "Do not claim to have used files or external tools unless results are supplied. "
                        + ("The supervisor classified this request as out of scope. Briefly and politely explain that it is outside the supported capabilities; do not invent tools or perform unrelated retrieval. " if state.get("route") == "out_of_scope" else "")
                    )),
                    HumanMessage(content=state["query"][:8000]),
                ])
                answer = response.content
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError("The model returned an empty answer.")
                result = {
                    "status": "completed", "summary": answer.strip()[:4000],
                    "data": {"answer": answer.strip()[:8000]},
                    "citations": [], "artifacts": [], "error": None,
                }
            except Exception as exc:
                result = {
                    "status": "failed", "summary": "The general assistant response could not be generated.",
                    "data": {}, "citations": [], "artifacts": [], "error": str(exc)[:500],
                }
    else:
        result = {
            "status": "completed",
            "summary": "This request is handled as a general assistant response.",
            "data": {}, "citations": [], "artifacts": [], "error": None,
        }
    return _record(state, "general", result, _empty_retrieval(state["query"]))


def run_action_proposal(state: AgentState) -> dict:
    result = prepare_action(state)["agent_result"]
    return _record(state, "tools_actions", result, _empty_retrieval(state["query"]))


def _merge_final_state(state: AgentState) -> dict:
    retrievals = state.get("retrievals", [])
    contexts = []
    sources = []
    results = []
    retrieval_methods = []
    for item in retrievals:
        context = str(item.get("context", "")).strip()
        if context and context not in contexts:
            contexts.append(context)
        for source in item.get("sources", []):
            if source not in sources:
                sources.append(source)
        for method in item.get("retrieval", []):
            if method not in retrieval_methods:
                retrieval_methods.append(method)
    # for result in state.get("agent_results", []):
    #     results.append(result)
    results = list(state.get("agent_results", []))

    # if not results:
    #     final_result = state.get("agent_result", {
    #         "status": "failed", "summary": "No specialist result was produced.",
    #         "data": {}, "citations": [], "artifacts": [], "error": "empty_workflow",
    #     })
    # elif len(results) == 1:
    #     final_result = results[0]
    # else:
    #     statuses = [result.get("status") for result in results]
    #     final_result = {
    #         "status": "needs_approval" if "needs_approval" in statuses else ("failed" if all(s == "failed" for s in statuses) else "completed"),
    #         "summary": "Supervisor coordinated multiple specialists.",
    #         "data": {"specialist_results": results},
    #         "citations": [citation for result in results for citation in result.get("citations", [])],
    #         "artifacts": [artifact for result in results for artifact in result.get("artifacts", [])],
    #         "error": "; ".join(str(result.get("error")) for result in results if result.get("error")) or None,
    #     }
    if not results:
        final_result = state.get("agent_result", {
            "status": "failed",
            "summary": "No specialist result was produced.",
            "data": {},
            "citations": [],
            "artifacts": [],
            "error": "empty_workflow",
        })
    elif len(results) == 1:
        final_result = {
            key: value
            for key, value in results[0].items()
            if key != "agent"
        }
    else:
        clean_results = [
            {key: value for key, value in result.items() if key != "agent"}
            for result in results
        ]

        statuses = [result.get("status") for result in clean_results]

        final_result = {
            "status": (
                "needs_approval"
                if "needs_approval" in statuses
                else (
                    "failed"
                    if all(status == "failed" for status in statuses)
                    else "completed"
                )
            ),
            "summary": "Supervisor coordinated multiple specialists.",
            "data": {"specialist_results": clean_results},
            "citations": [
                citation
                for result in clean_results
                for citation in result.get("citations", [])
            ],
            "artifacts": [
                artifact
                for result in clean_results
                for artifact in result.get("artifacts", [])
            ],
            "error": "; ".join(
                str(result.get("error"))
                for result in clean_results
                if result.get("error")
            ) or None,
        }

    final_retrieval = {
        "query": state.get("query", ""),
        "results": [hit for item in retrievals for hit in item.get("results", [])],
        "context": "\n\n".join(contexts)[:24000],
        "sources": sources,
        "retrieval": retrieval_methods,
        "retrieval_scope": next(
            (item.get("retrieval_scope") for item in retrievals if item.get("retrieval_scope")),
            "unknown",
        ),
        "workspace_file_count": max(
            (int(item.get("workspace_file_count", 0) or 0) for item in retrievals),
            default=0,
        ),
        "conversation_file_count": max(
            (int(item.get("conversation_file_count", 0) or 0) for item in retrievals),
            default=0,
        ),
    }

    execution_events = list(state.get("execution_trace", []))

    visited_agents = list(dict.fromkeys(state.get("visited_agents", [])))

    agent_executions = []

    for route in visited_agents:
        matching_results = [
            result
            for result in reversed(results)
            if result.get("agent") == route
        ]

        agent_status = (
            matching_results[0].get("status", "unknown")
            if matching_results
            else "unknown"
        )

        agent_executions.append({
            "name": route,
            "status": agent_status,
            "tools": [],
        })

    execution = {
        "status": final_result.get("status", "unknown"),
        "agents": agent_executions,
        "final_agent": (
            visited_agents[-1]
            if visited_agents
            else state.get("route")
        ),
        "events": execution_events,
        "model_calls": sum(
            int(event.get("model_calls", 0) or 0)
            for event in execution_events
            if isinstance(event, dict)
        ),
    }

    return {
        "agent_result": final_result,
        "retrieval": final_retrieval,
        "execution": execution,
    }


def _next_route(state: AgentState) -> str:
    route = state.get("next_route", "done")
    if route == "done":
        return "finalize"
    if route == "general":
        return "general"
    if route != "knowledge":
        return "finalize"
    if route in state.get("visited_agents", []):
        return "finalize"
    if state.get("handoff_count", 0) > 2:
        return "finalize"
    return route


def run_supervisor_node(state: AgentState) -> dict:
    # Ticket workflows enter through the same main Supervisor graph as chat.
    # The Supervisor routes ticket state to the dedicated resolution subgraph.
    if state.get("workflow_type") == "support_ticket":
        log_execution_event(
            "agent_routed", user_id=state.get("user_id"),
            ticket_id=getattr(state.get("support_ticket"), "id", None),
            workflow="ticket", status="routed", agent="support_resolution",
        )
        return {
            "route": "support_resolution",
            "execution_trace": [{
                "type": "routing",
                "agent": "supervisor",
                "selected_route": "support_resolution",
                "status": "completed",
            }],
        }

    result = route_request(state)
    log_execution_event(
        "agent_routed", user_id=state.get("user_id"),
        conversation_id=state.get("conversation_id"),
        status="routed", agent=result.get("route", "general"),
        details={"reason": (result.get("execution_trace") or [{}])[0].get("reason")},
    )
    return {
        **result,
        "execution_trace": result.get("execution_trace", [{
            "type": "routing_decision",
            "agent": "supervisor",
            "route": result.get("route", "general"),
        }]),
    }


def run_support_resolution_node(state: AgentState) -> dict:
    ticket = state["support_ticket"]
    resolution = run_support_resolution(
        ticket=ticket,
        triage=state.get("support_triage") or {},
        customer_history=state.get("support_customer_history") or {},
        duplicate_of=state.get("support_duplicate_of"),
        db=state["db"],
        user_id=state["user_id"],
        tool_query=state.get("support_tool_query"),
    )
    subgraph_trace = resolution.pop("execution_trace", [])
    return {
        "support_resolution": resolution,
        "execution_trace": subgraph_trace,
    }


def run_review_node(state: AgentState) -> dict:
    result = review_specialist_result(state)

    return {
        **result,
        "execution_trace": result.get("execution_trace", [{
            "type": "handoff_decision",
            "agent": "supervisor",
            "next_route": result.get("next_route", "done"),
        }]),
    }

def build_agent_graph():
    graph = StateGraph(AgentState)
    graph.add_node("supervisor", run_supervisor_node)
    graph.add_node("knowledge", retrieve_for_knowledge_agent)
    graph.add_node("tools_actions", run_action_proposal)
    graph.add_node("general", run_general_response)
    graph.add_node("review", run_review_node)
    graph.add_node("finalize", _merge_final_state)
    graph.add_node("support_resolution", run_support_resolution_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        lambda state: state.get("route", "general"),
        {
            "knowledge": "knowledge",
            "tools_actions": "tools_actions",
            "general": "general",
            "out_of_scope": "general",
            "support_resolution": "support_resolution",
        },
    )
    graph.add_edge("support_resolution", END)
    graph.add_conditional_edges(
        "knowledge", lambda state: "review", {"review": "review"}
    )
    graph.add_conditional_edges(
        "review", _next_route,
        {"knowledge": "knowledge", "general": "general", "finalize": "finalize"},
    )
    graph.add_edge("tools_actions", "finalize")
    graph.add_edge("general", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


agent_graph = build_agent_graph()


def run_agent_workflow(db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID, query: str, task_id: uuid.UUID | None = None, answer_general: bool = False) -> dict[str, Any]:
    # Include recent user turns so short follow-ups such as "can you try again now"
    # retain the intent of an earlier attachment-inspection request.
    workflow_started = perf_counter()
    prior_user_messages = db.scalars(
        select(Message.content)
        .where(
            Message.conversation_id == conversation_id,
            Message.role == "user",
            Message.content != query,
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(8)
    ).all()
    recent_context = "\n".join(reversed([str(item) for item in prior_user_messages]))
    execution_id = uuid.uuid4()
    log_execution_event("workflow_started", user_id=user_id, conversation_id=conversation_id, status="started")
    try:
        with execution_log_context(user_id=user_id, conversation_id=conversation_id, workflow="conversation", execution_id=execution_id):
            result = agent_graph.invoke({
                "db": db, "user_id": user_id, "conversation_id": conversation_id, "query": query,
                "recent_conversation_context": recent_context,
                "task_id": task_id, "answer_general": answer_general,
                "visited_agents": [], "handoff_count": 0,
                "agent_results": [], "retrievals": [],
                "execution_trace": [],
            })
    except Exception:
        log_execution_event("workflow_failed", user_id=user_id, conversation_id=conversation_id, status="failed")
        raise
    log_execution_event("workflow_completed", user_id=user_id, conversation_id=conversation_id, status="completed", elapsed_ms=(perf_counter() - workflow_started) * 1000, details={"visited_agents": result.get("visited_agents", [])})
    logger.info("chat_timing stage=agent_graph elapsed_ms=%.2f visited_agents=%s", (perf_counter() - workflow_started) * 1000, result.get("visited_agents", []))
    return result


def run_support_ticket_workflow(
    db: Session, user_id: uuid.UUID, ticket: Any, tool_query: str | None = None
) -> dict[str, Any]:
    """Run ticket resolution through the main Supervisor and its resolution subgraph."""
    workflow_started = perf_counter()
    execution_id = uuid.uuid4()
    log_execution_event("workflow_started", user_id=user_id, ticket_id=getattr(ticket, "id", None), workflow="ticket", status="started")
    try:
        with execution_log_context(user_id=user_id, ticket_id=getattr(ticket, "id", None), workflow="ticket", execution_id=execution_id):
            result = agent_graph.invoke({
                "db": db,
                "user_id": user_id,
                "query": f"Support ticket: {ticket.subject}\n{ticket.body}",
                "workflow_type": "support_ticket",
                "support_ticket": ticket,
                "support_triage": ticket.triage or {},
                "support_customer_history": (ticket.triage or {}).get("customer_history", {}),
                "support_duplicate_of": ticket.duplicate_of,
                "support_tool_query": tool_query,
                "visited_agents": [],
                "handoff_count": 0,
                "agent_results": [],
                "retrievals": [],
                "execution_trace": [],
            })
    except Exception:
        log_execution_event("workflow_failed", user_id=user_id, ticket_id=getattr(ticket, "id", None), workflow="ticket", status="failed")
        raise
    log_execution_event("workflow_completed", user_id=user_id, ticket_id=getattr(ticket, "id", None), workflow="ticket", status="completed", elapsed_ms=(perf_counter() - workflow_started) * 1000, details={"visited_agents": result.get("visited_agents", [])})
    resolution = dict(result.get("support_resolution") or {})
    resolution["execution_trace"] = result.get("execution_trace", [])
    return resolution
