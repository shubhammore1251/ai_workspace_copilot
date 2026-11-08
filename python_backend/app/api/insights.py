from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.db.session import get_db
from app.models.user import User
from app.services.support_insights_service import (
    build_insights_overview,
    generate_ai_insights,
)

router = APIRouter(prefix="/insights", tags=["Support Insights"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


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
    return build_insights_overview(db, user.id, period_days)


@router.post("/generate", dependencies=[Depends(require_csrf)])
def post_generate_insights(
    db: DbSession,
    user: CurrentUser,
    period_days: int = Query(default=30, ge=7, le=90),
):
    """Generate evidence-backed insights with one LLM call; no agent workflow."""
    _validate_period(period_days)
    return generate_ai_insights(db, user.id, period_days)
