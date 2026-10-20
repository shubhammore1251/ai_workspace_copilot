import uuid

from sqlalchemy.orm import Session

from app.agents.schemas import AgentResult
from app.models import Task, TaskEvent
from app.tools.registry import classify_action_request


def run_tools_actions_agent(
    db: Session,
    user_id: uuid.UUID,
    query: str,
) -> dict:
    """Record an action request for approval without executing it."""

    capability = classify_action_request(query)
    read_only = capability["allowlisted"] and capability["access"] == "read"
    supported = capability["allowlisted"]
    approval_required = bool(supported and capability["requires_approval"])
    capability_unavailable = read_only or not supported
    task_status = "failed" if capability_unavailable else "waiting_for_approval"
    task = Task(
        user_id=user_id,
        title="Review requested action",
        input_text=query,
        status=task_status,
        progress=0,
        result={
            "approval_required": approval_required,
            "execution_available": False,
            "requested_action": query,
            "capability": capability,
            "reason": "The approved-action executor is not enabled.",
        },
    )

    db.add(task)
    db.flush()

    event = TaskEvent(
        task_id=task.id,
        event_type="capability_unavailable" if capability_unavailable else "approval_requested",
        message=(
            "This read-only capability is allowlisted but its executor is not enabled."
            if read_only
            else (
                "The requested action is not in the tool allowlist and cannot be executed."
                if not supported
                else "The requested write action has been recorded for approval."
            )
        ),
        details={
            "approval_required": approval_required,
            "execution_available": False,
            "capability": capability,
        },
    )

    db.add(event)

    agent_result = AgentResult(
        status="failed" if capability_unavailable else "needs_approval",
        summary=(
            "The read-only capability is recognized, but execution is unavailable. "
            "No approval is needed for a read, and no external action was executed."
            if read_only
            else (
                "This action is not allowlisted, so no approval request was created and nothing was executed."
                if not supported
                else "The write action has been recorded for approval. No external action has been executed, and the approved-action executor is not yet enabled."
            )
        ),
        data={
            "task_id": str(task.id),
            "approval_required": approval_required,
            "execution_available": False,
            "requested_action": query,
            "capability": capability,
        },
        error="approved_action_executor_unavailable" if capability_unavailable else None,
        citations=[],
        artifacts=[],
    )

    db.commit()

    return agent_result.model_dump(mode="json")