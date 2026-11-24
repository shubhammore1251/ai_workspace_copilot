import secrets
import uuid
import hmac
import hashlib

from datetime import datetime, timezone, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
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
)
from app.db.session import get_db
from app.models.email_otp import EmailOtp
from app.models.user import User
from app.models.user_session import UserSession
from app.models.workspace import Workspace
from app.schemas.auth import (
    AuthResponse,
    CSRFTokenResponse,
    CurrentSessionResponse,
    EmailRequest,
    LoginRequest,
    MessageResponse,
    OtpRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionResponse,
    UserResponse,
    WorkspaceResponse,
)
from app.services.smtp_email_service import send_otp_email


router = APIRouter(prefix="/auth", tags=["Authentication"])
DbSession = Annotated[Session, Depends(get_db)]

EMAIL_VERIFICATION = "email_verification"
PASSWORD_RESET = "password_reset"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_session(
    db: Session, user: User, request: Request
) -> tuple[UserSession, str]:
    now = _now()
    raw_token = generate_session_token()

    record = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        created_at=now,
        last_seen_at=now,
        expires_at=min(
            now + timedelta(minutes=settings.session_idle_minutes),
            now + timedelta(hours=settings.session_absolute_hours),
        ),
        absolute_expires_at=now + timedelta(hours=settings.session_absolute_hours),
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


def _issue_otp(db: Session, user: User, purpose: str) -> str:
    now = _now()

    latest_otp = db.scalar(
        select(EmailOtp)
        .where(
            EmailOtp.user_id == user.id,
            EmailOtp.purpose == purpose,
        )
        .order_by(EmailOtp.created_at.desc())
        .limit(1)
    )

    previous_hash = latest_otp.code_hash if latest_otp else None

    db.execute(
        update(EmailOtp)
        .where(
            EmailOtp.user_id == user.id,
            EmailOtp.purpose == purpose,
            EmailOtp.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )

    while True:
        code = f"{secrets.randbelow(1_000_000):06d}"

        code_hash = hmac.new(
            settings.csrf_secret_key.encode("utf-8"),
            code.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        if code_hash != previous_hash:
            break

    db.add(
        EmailOtp(
            user_id=user.id,
            purpose=purpose,
            code_hash=code_hash,
            expires_at=now + timedelta(minutes=settings.email_otp_expiry_minutes),
        )
    )

    db.commit()
    return code


def _send_otp(db: Session, user: User, purpose: str) -> None:
    code = _issue_otp(db, user, purpose)

    try:
        send_otp_email(
            recipient=user.email,
            code=code,
            purpose=purpose,
        )
    except Exception as exc:
        # Keep the account/token so the user can request another code;
        # never expose SMTP details.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email delivery is temporarily unavailable. Please try again shortly.",
        ) from exc


def _consume_otp(db: Session, user: User, purpose: str, code: str) -> None:
    now = _now()

    record = db.scalar(
        select(EmailOtp)
        .where(
            EmailOtp.user_id == user.id,
            EmailOtp.purpose == purpose,
            EmailOtp.consumed_at.is_(None),
        )
        .order_by(EmailOtp.created_at.desc())
        .with_for_update()
    )

    if (
        record is None
        or record.expires_at <= now
        or record.attempts >= settings.email_otp_max_attempts
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification code",
        )

    submitted_hash = hmac.new(
        settings.csrf_secret_key.encode("utf-8"),
        code.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(record.code_hash, submitted_hash):
        record.attempts += 1
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification code",
        )

    record.consumed_at = now


@router.post(
    "/register",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> MessageResponse:
    require_origin(request)

    email = str(payload.email).strip().lower()

    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(
            status_code=409,
            detail="Unable to register with these details",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        is_email_verified=False,
    )

    db.add(user)

    try:
        db.flush()
        db.add(
            Workspace(
                owner_user_id=user.id,
                name=payload.workspace_name.strip(),
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to register with these details",
        ) from None

    _send_otp(db, user, EMAIL_VERIFICATION)

    return MessageResponse(
        message="Account created. Verification code sent to your email."
    )


@router.post("/verify-email", response_model=AuthResponse)
@limiter.limit("10/minute")
def verify_email(
    payload: OtpRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> AuthResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if user is None or user.is_email_verified:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification code",
        )

    _consume_otp(db, user, EMAIL_VERIFICATION, payload.code)
    user.is_email_verified = True

    _, raw_token = create_session(db, user, request)

    db.commit()
    set_session_cookie(response, raw_token)

    return AuthResponse(
        user=UserResponse.model_validate(user),
        csrf_token=generate_csrf_token(raw_token),
    )


@router.post("/resend-verification", response_model=MessageResponse)
@limiter.limit("3/10 minutes")
def resend_verification(
    payload: EmailRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> MessageResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if user is not None and not user.is_email_verified:
        _send_otp(db, user, EMAIL_VERIFICATION)

    return MessageResponse(
        message="If the account requires verification, a code has been sent."
    )


@router.post("/login", response_model=AuthResponse)
@limiter.limit("5/minute")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> AuthResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if (
        user is None
        or not user.is_active
        or not verify_password(user.password_hash, payload.password)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not user.is_email_verified:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email before signing in",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    old_token = request.cookies.get(settings.session_cookie_name)

    if old_token:
        old = db.scalar(
            select(UserSession).where(
                UserSession.token_hash == hash_session_token(old_token),
                UserSession.revoked_at.is_(None),
            )
        )

        if old is not None:
            old.revoked_at = _now()

    _, raw_token = create_session(db, user, request)

    db.commit()
    set_session_cookie(response, raw_token)

    return AuthResponse(
        user=UserResponse.model_validate(user),
        csrf_token=generate_csrf_token(raw_token),
    )


@router.post("/forgot-password", response_model=MessageResponse)
@limiter.limit("3/10 minutes")
def forgot_password(
    payload: EmailRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> MessageResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if user is not None and user.is_active and user.is_email_verified:
        _send_otp(db, user, PASSWORD_RESET)

    return MessageResponse(
        message="If an eligible account exists, a password reset code has been sent."
    )


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit("5/10 minutes")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> MessageResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if user is None or not user.is_active or not user.is_email_verified:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset code",
        )

    _consume_otp(db, user, PASSWORD_RESET, payload.code)

    user.password_hash = hash_password(payload.new_password)

    db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=_now())
    )

    db.commit()

    return MessageResponse(message="Password reset successfully. Please sign in again.")


@router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    db: DbSession,
    session: Annotated[UserSession, Depends(require_csrf)],
) -> MessageResponse:
    session.revoked_at = _now()
    db.commit()

    clear_session_cookie(response)

    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserResponse)
def me(
    user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse.model_validate(user)


@router.get("/session", response_model=CurrentSessionResponse)
def current_session(
    db: DbSession,
    session: Annotated[UserSession, Depends(get_current_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> CurrentSessionResponse:
    workspace = db.scalar(
        select(Workspace)
        .where(Workspace.owner_user_id == user.id)
        .order_by(Workspace.created_at.asc())
    )

    return CurrentSessionResponse(
        user=UserResponse.model_validate(user),
        session=SessionResponse.model_validate(session),
        workspace=WorkspaceResponse.model_validate(workspace) if workspace else None,
    )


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
            UserSession.expires_at > _now(),
            UserSession.absolute_expires_at > _now(),
        )
        .order_by(UserSession.created_at.desc())
    ).all()

    return [SessionResponse.model_validate(record) for record in records]


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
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
            status_code=404,
            detail="Session not found",
        )

    record.revoked_at = _now()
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

    return CSRFTokenResponse(csrf_token=generate_csrf_token(raw_token))
