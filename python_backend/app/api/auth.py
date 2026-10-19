import uuid
from datetime import datetime, timezone, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.limiter import limiter

from app.api.dependencies import (
    get_current_session,
    get_current_user,
    require_csrf,
    require_origin,
)

from app.core.config import settings
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    password_needs_rehash,
    verify_password,
    verify_csrf_token,
) 

from app.db.session import get_db
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    SessionResponse,
    UserResponse,
)

from app.schemas.auth import CSRFTokenResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])

DbSession = Annotated[Session, Depends(get_db)]

def create_session(
    db: Session,
    user: User,
    request: Request,
) -> tuple[UserSession, str]:
    now = datetime.now(timezone.utc)
    raw_token = generate_session_token()

    record = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(
            minutes=settings.session_idle_minutes
        ),
        absolute_expires_at=now + timedelta(
            hours=settings.session_absolute_hours
        ),
        user_agent=request.headers.get("user-agent", "")[:512] or None,
    )

    db.add(record)
    db.flush()

    return record, raw_token


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
        max_age=settings.session_absolute_hours * 3600,
    )
    
      
def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )
    
    
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> UserResponse:
    require_origin(request)

    email = str(payload.email).strip().lower()

    existing = db.scalar(select(User.id).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to register with these details",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to register with these details",
        ) from None

    return UserResponse.model_validate(user)


@router.post("/login", response_model=AuthResponse)
@limiter.limit("5/minute")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> AuthResponse:
    require_origin(request)

    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if (
        user is None
        or not user.is_active
        or not verify_password(user.password_hash, payload.password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    # Rotate the current session on login.
    old_token = request.cookies.get(settings.session_cookie_name)
    if old_token:
        old_session = db.scalar(
            select(UserSession).where(
                UserSession.token_hash == hash_session_token(old_token),
                UserSession.revoked_at.is_(None),
            )
        )
        if old_session is not None:
            old_session.revoked_at = datetime.now(timezone.utc)

    _, raw_token = create_session(db, user, request)
    db.commit()

    set_session_cookie(response, raw_token)

    return AuthResponse(
        user=UserResponse.model_validate(user),
        csrf_token=generate_csrf_token(raw_token),
    )


# @router.post("/logout", response_model=MessageResponse)
# def logout(
#     request: Request,
#     response: Response,
#     db: DbSession,
#     session: Annotated[
#         UserSession, Depends(get_current_session)
#     ],
# ) -> MessageResponse:
#     require_origin(request)

#     raw_token = request.cookies.get(settings.session_cookie_name)
#     supplied_csrf = request.headers.get("X-CSRF-Token", "")

#     if not raw_token or not verify_csrf_token(raw_token, supplied_csrf):
#         raise HTTPException(
#             status_code=status.HTTP_403_FORBIDDEN,
#             detail="CSRF validation failed",
#         )

#     session.revoked_at = datetime.now(timezone.utc)
#     db.commit()
#     clear_session_cookie(response)

#     return MessageResponse(message="Logged out")


@router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    db: DbSession,
    session: Annotated[UserSession, Depends(require_csrf)],
) -> MessageResponse:
    session.revoked_at = datetime.now(timezone.utc)
    db.commit()

    clear_session_cookie(response)

    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserResponse)
def me(
    user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse.model_validate(user)


@router.get("/sessions", response_model=list[SessionResponse])
def list_sessions(
    db: DbSession,
    session: Annotated[UserSession, Depends(get_current_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> list[SessionResponse]:
    records = db.scalars(
        select(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(timezone.utc),
            UserSession.absolute_expires_at > datetime.now(timezone.utc),
        )
        .order_by(UserSession.created_at.desc())
    ).all()

    return [
        SessionResponse.model_validate(record)
        for record in records
    ]


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
)
def revoke_session(
    session_id: uuid.UUID,
    db: DbSession,
    current: Annotated[UserSession, Depends(require_csrf)],
) -> MessageResponse:
    record = db.scalar(
        select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == current.user_id,
            UserSession.revoked_at.is_(None),
        )
    )

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    record.revoked_at = datetime.now(timezone.utc)
    db.commit()

    return MessageResponse(message="Session revoked")


@router.get("/csrf", response_model=CSRFTokenResponse)
def get_csrf_token(
    request: Request,
    session: Annotated[UserSession, Depends(get_current_session)],
) -> CSRFTokenResponse:
    require_origin(request)

    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )

    return CSRFTokenResponse(
        csrf_token=generate_csrf_token(raw_token)
    )
