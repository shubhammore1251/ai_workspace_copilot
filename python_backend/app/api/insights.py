from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_workspace_user, require_csrf
from app.db.session import get_db
from app.models.user import User
from app.services.support_insights_service import (
    build_insights_overview,
    get_cached_insights,
)

router = APIRouter(prefix="/insights", tags=["Support Insights"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_workspace_user)]


def _validate_period(period_days: int) -> int:
    if period_days not in {7, 30, 90}:
        raise HTTPException(
            status_code=422,
            detail="period_days must be one of: 7, 30, 90",
        )
    return period_days


@router.get("/overview")
def get_insights_overview(
    db: DbSession,
    user: CurrentUser,
    period_days: int = Query(default=30, ge=7, le=90),
):
    """Return deterministic, authenticated-user support metrics."""
    _validate_period(period_days)
    overview = build_insights_overview(db, user.id, period_days)
    overview["ai_insights"] = get_cached_insights(db, user.id, 30)
    return overview


@router.post("/generate", dependencies=[Depends(require_csrf)])
def post_generate_insights(
    db: DbSession,
    user: CurrentUser,
    period_days: int = Query(default=30, ge=7, le=90),
):
    """Backward-compatible read-only endpoint; the Inngest cron function owns refresh scheduling."""
    _validate_period(period_days)
    return get_cached_insights(db, user.id, 30)
