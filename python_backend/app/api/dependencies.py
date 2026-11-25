from datetime import datetime, timezone, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    hash_session_token,
    verify_csrf_token,
)
from app.db.session import get_db
from app.models.user import User
from app.models.user_session import UserSession


def require_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    allowed = {
        item.strip().rstrip("/")
        for item in settings.frontend_origins.split(",")
        if item.strip()
    }

    if not origin or origin.rstrip("/") not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin not allowed",
        )


def get_current_session(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> UserSession:
    token = request.cookies.get(settings.session_cookie_name)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    now = datetime.now(timezone.utc)

    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
            UserSession.absolute_expires_at > now,
        )
    )

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    # Only requests associated with recent foreground user interaction extend
    # the idle timeout. Background polling/heartbeats must not keep sessions alive.
    user_activity = request.headers.get("X-User-Activity", "").lower() == "true"
    idle_window = timedelta(minutes=settings.session_idle_minutes)
    refresh_interval = timedelta(minutes=1)
    if user_activity and now - session.last_seen_at >= refresh_interval:
        session.last_seen_at = now
        session.expires_at = min(
            now + idle_window,
            session.absolute_expires_at,
        )
        db.commit()

    return session


def get_current_user(
    session: Annotated[UserSession, Depends(get_current_session)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    user = db.get(User, session.user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    return user


def require_csrf(
    request: Request,
    session: Annotated[UserSession, Depends(get_current_session)],
) -> UserSession:
    require_origin(request)

    raw_token = request.cookies.get(settings.session_cookie_name)
    supplied_token = request.headers.get("X-CSRF-Token", "")

    if not raw_token or not verify_csrf_token(raw_token, supplied_token):
        raise HTTPException(
            status_code=403,
            detail="CSRF validation failed",
        )

    return session


def get_current_workspace_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Workspace access is not available to administrator accounts",
        )
    return user
