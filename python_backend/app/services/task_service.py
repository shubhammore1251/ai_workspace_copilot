
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Task, TaskEvent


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
        # Record the decision. A worker/agent must resume execution separately.
        task.status = "queued"
        event_type = "approval_granted"
        message = "Approval recorded; task queued to resume."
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
