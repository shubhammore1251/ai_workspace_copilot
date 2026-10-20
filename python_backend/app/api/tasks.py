import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models import User
from app.schemas.tasks import (
    TaskActionResponse,
    TaskCreate,
    TaskEventResponse,
    TaskListResponse,
    TaskResponse,
)
from app.services.task_service import (
    create_task,
    execute_task,
    execute_approved_action,
    decide_task_approval,
    get_task_events,
    get_user_task,
    list_user_tasks,
)

router = APIRouter(prefix="/tasks", tags=["Tasks"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_task_endpoint(
    payload: TaskCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    return create_task(
        db=db,
        user_id=current_user.id,
        title=payload.title,
        input_text=payload.input_text,
    )


@router.get("", response_model=TaskListResponse)
def list_tasks_endpoint(
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    tasks, total = list_user_tasks(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )
    return {"items": tasks, "total": total}


@router.get("/{task_id}", response_model=TaskResponse)
def get_task_endpoint(
    task_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    return get_user_task(db, current_user.id, task_id)


@router.get("/{task_id}/events", response_model=list[TaskEventResponse])
def get_task_events_endpoint(
    task_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    return get_task_events(db, current_user.id, task_id)


@router.post(
    "/{task_id}/run",
    response_model=TaskResponse,
    dependencies=[Depends(require_csrf)],
)
def run_task_endpoint(
    task_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    """Execute a queued task through the supervisor/specialist workflow."""
    return execute_task(db, current_user.id, task_id)


@router.post(
    "/{task_id}/approve",
    response_model=TaskActionResponse,
    dependencies=[Depends(require_csrf)],
)
def approve_task_endpoint(
    task_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    task = decide_task_approval(
        db, current_user.id, task_id, approve=True
    )
    if task.result and isinstance(task.result, dict) and task.result.get("action_plan"):
        task = execute_approved_action(db, current_user.id, task_id)
    return {"message": "Approval recorded; approved action execution attempted when an action plan was present.", "task": task}


@router.post(
    "/{task_id}/reject",
    response_model=TaskActionResponse,
    dependencies=[Depends(require_csrf)],
)
def reject_task_endpoint(
    task_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    task = decide_task_approval(
        db, current_user.id, task_id, approve=False
    )
    return {"message": "Rejection recorded; task cancelled.", "task": task}
