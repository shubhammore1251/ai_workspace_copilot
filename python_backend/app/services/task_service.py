import json
import math
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Task, TaskEvent
from app.tools.registry import PROVIDERS, classify_tool_name, provider_for_tool_name


def _sanitize_json_value(value):
    """Convert nested provider/pandas values into strict JSON-compatible data."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _sanitize_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json_value(item) for item in value]
    scalar = getattr(value, "item", None)
    if callable(scalar):
        try:
            return _sanitize_json_value(scalar())
        except Exception:
            pass
    return str(value)


def _json_safe_action_output(value):
    safe_value = _sanitize_json_value(value)
    encoded = json.dumps(safe_value, ensure_ascii=False, default=str)
    if len(encoded) > 12_000:
        return encoded[:12_000]
    return json.loads(encoded)


def _json_safe_data(value):
    """Convert specialist output (including NumPy scalars) to JSON primitives."""
    return _sanitize_json_value(value)

def create_task(
    db: Session,
    user_id: uuid.UUID,
    title: str,
    input_text: str,
) -> Task:
    task = Task(
        user_id=user_id,
        title=title,
        input_text=input_text,
        status="queued",
        progress=0,
    )
    db.add(task)
    db.flush()

    db.add(
        TaskEvent(
            task_id=task.id,
            event_type="created",
            message="Task created and queued.",
            details={"status": "queued", "progress": 0},
        )
    )
    db.commit()
    db.refresh(task)
    return task


def get_user_task(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
) -> Task:
    task = db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.user_id == user_id,
        )
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


def list_user_tasks(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Task], int]:
    total = db.scalar(
        select(func.count()).select_from(Task).where(Task.user_id == user_id)
    ) or 0

    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.user_id == user_id)
            .order_by(Task.created_at.desc(), Task.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return tasks, total


def get_task_events(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
) -> list[TaskEvent]:
    # Verify ownership before retrieving event history.
    get_user_task(db, user_id, task_id)

    return list(
        db.scalars(
            select(TaskEvent)
            .where(TaskEvent.task_id == task_id)
            .order_by(TaskEvent.created_at.asc(), TaskEvent.id.asc())
        ).all()
    )


def decide_task_approval(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
    approve: bool,
) -> Task:
    task = get_user_task(db, user_id, task_id)

    if task.status != "waiting_for_approval":
        raise HTTPException(
            status_code=409,
            detail="Task is not waiting for approval.",
        )

    now = datetime.now(timezone.utc)

    if approve:
        # Record the decision; the API then executes a persisted approved action plan.
        task.status = "queued"
        event_type = "approval_granted"
        message = "Approval recorded; task queued for approved-action execution."
        details = {"decision": "approved", "status": "queued"}
    else:
        task.status = "cancelled"
        task.completed_at = now
        event_type = "approval_rejected"
        message = "Approval rejected; task cancelled."
        details = {"decision": "rejected", "status": "cancelled"}

    db.add(
        TaskEvent(
            task_id=task.id,
            event_type=event_type,
            message=message,
            details=details,
        )
    )
    db.commit()
    db.refresh(task)
    return task


def execute_task(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
) -> Task:
    """Run a queued task through the same LangGraph workflow used by chat."""
    task = get_user_task(db, user_id, task_id)
    if task.status != "queued":
        raise HTTPException(
            status_code=409,
            detail="Only queued tasks can be run.",
        )

    now = datetime.now(timezone.utc)
    task.status = "running"
    task.progress = 10
    task.started_at = now
    task.error_code = None
    task.error_message = None
    db.add(TaskEvent(
        task_id=task.id,
        event_type="started",
        message="Task execution started through the agent workflow.",
        details={"status": "running", "progress": 10},
    ))
    db.commit()

    try:
        from app.agents.supervisor.graph import run_agent_workflow

        workflow = run_agent_workflow(
            db=db,
            user_id=user_id,
            query=task.input_text,
            task_id=task.id,
            answer_general=True,
        )
        db.refresh(task)
        # The tools agent has persisted a write plan and changed this task to
        # waiting_for_approval. Do not overwrite that state with completion.
        if task.status == "waiting_for_approval":
            return task

        result = workflow.get("agent_result") or {}
        task.result = _json_safe_data(result)
        task.progress = 100
        task.completed_at = datetime.now(timezone.utc)
        if result.get("status") == "failed":
            task.status = "failed"
            task.error_code = str(result.get("error") or "agent_failed")[:100]
            task.error_message = str(result.get("summary") or "Agent task failed")[:2000]
            event_type = "failed"
            message = "Agent workflow failed."
        elif result.get("status") == "needs_approval":
            # Defensive fallback if an agent returned approval without persisting it.
            task.status = "failed"
            task.error_code = "approval_task_not_persisted"
            task.error_message = "The approval request was not persisted correctly."
            event_type = "failed"
            message = task.error_message
        else:
            task.status = "completed"
            task.error_code = None
            task.error_message = None
            event_type = "completed"
            message = "Agent workflow completed."
        db.add(TaskEvent(
            task_id=task.id,
            event_type=event_type,
            message=message,
            details={"status": task.status, "progress": task.progress},
        ))
        db.commit()
        db.refresh(task)
        return task
    except Exception as exc:
        db.rollback()
        task = get_user_task(db, user_id, task_id)
        task.status = "failed"
        task.progress = 100
        task.completed_at = datetime.now(timezone.utc)
        task.error_code = "agent_workflow_failed"
        task.error_message = str(exc)[:2000]
        db.add(TaskEvent(
            task_id=task.id,
            event_type="failed",
            message="Agent workflow raised an error.",
            details={"error": str(exc)[:500]},
        ))
        db.commit()
        db.refresh(task)
        return task


def execute_approved_action(
    db: Session,
    user_id: uuid.UUID,
    task_id: uuid.UUID,
) -> Task:
    """Execute only a persisted, explicitly approved Composio write plan."""
    task = get_user_task(db, user_id, task_id)
    result = task.result or {}
    plan = result.get("action_plan") if isinstance(result, dict) else None
    if task.status != "queued" or not isinstance(plan, dict) or plan.get("requires_approval") is not True:
        return task
    provider = str(plan.get("provider", ""))
    tool_name = str(plan.get("tool_name", ""))
    connected_account_id = str(plan.get("connected_account_id", ""))
    if (
        provider not in PROVIDERS
        or provider_for_tool_name(tool_name) != provider
        or classify_tool_name(tool_name, provider) != "write"
        or not connected_account_id
    ):
        task.status = "failed"
        task.error_code = "approved_action_policy_denied"
        task.error_message = "The approved action did not match the persisted provider policy."
        task.completed_at = datetime.now(timezone.utc)
        db.add(TaskEvent(
            task_id=task.id,
            event_type="approved_action_failed",
            message="The approved action was rejected by provider policy validation.",
            details={"provider": provider, "tool_name": tool_name},
        ))
        db.commit()
        db.refresh(task)
        return task

    task.status = "running"
    task.progress = 75
    db.add(TaskEvent(
        task_id=task.id,
        event_type="approved_action_started",
        message="The approved external action is being executed.",
        details={"tool_name": plan.get("tool_name"), "provider": plan.get("provider")},
    ))
    db.commit()

    try:
        from app.services.composio_tool_service import invoke_composio_tool

        action_output = invoke_composio_tool(
            db=db,
            user_id=user_id,
            tool_name=tool_name,
            arguments=plan.get("arguments") if isinstance(plan.get("arguments"), dict) else {},
            connected_account_id=connected_account_id,
        )
        task = get_user_task(db, user_id, task_id)
        task.status = "completed"
        task.progress = 100
        task.completed_at = datetime.now(timezone.utc)
        task.result = {
            **result,
            "execution_available": True,
            "execution_status": "completed",
            "action_result": _json_safe_action_output(action_output),
        }
        task.error_code = None
        task.error_message = None
        db.add(TaskEvent(
            task_id=task.id,
            event_type="approved_action_completed",
            message="The approved external action completed.",
            details={"tool_name": plan.get("tool_name")},
        ))
    except Exception as exc:
        db.rollback()
        task = get_user_task(db, user_id, task_id)
        task.status = "failed"
        task.progress = 100
        task.completed_at = datetime.now(timezone.utc)
        task.error_code = "approved_action_failed"
        task.error_message = str(exc)[:2000]
        task.result = {**result, "execution_status": "failed"}
        db.add(TaskEvent(
            task_id=task.id,
            event_type="approved_action_failed",
            message="The approved external action failed during execution.",
            details={"tool_name": plan.get("tool_name"), "error": str(exc)[:500]},
        ))
    db.commit()
    db.refresh(task)
    return task
