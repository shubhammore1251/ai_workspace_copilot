import secrets
import uuid
import hmac
import hashlib
import base64
import json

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
    FlowStartResponse,
    RouteTokenRequest,
    RouteTokenResponse,
    VerifyResetOtpRequest,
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
        samesite=settings.session_cookie_samesite,
        path="/",
        max_age=settings.session_absolute_hours * 3600,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.secure_cookies,
        samesite=settings.session_cookie_samesite,
    )


def _route_token(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    encoded = base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    signature = hmac.new(
        settings.csrf_secret_key.encode(),
        b"awc-route-access:" + encoded.encode(),
        hashlib.sha256,
    ).digest()
    return encoded + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def _decode_route_token(token: str, expected_purpose: str) -> dict:
    try:
        encoded, supplied_signature = token.split(".", 1)
        expected_signature = hmac.new(
            settings.csrf_secret_key.encode(),
            b"awc-route-access:" + encoded.encode(),
            hashlib.sha256,
        ).digest()
        supplied = base64.urlsafe_b64decode(
            supplied_signature + "=" * (-len(supplied_signature) % 4)
        )
        if not hmac.compare_digest(expected_signature, supplied):
            raise ValueError("signature")
        raw = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        data = json.loads(raw)
        if data.get("purpose") != expected_purpose or int(data.get("exp", 0)) <= int(
            _now().timestamp()
        ):
            raise ValueError("expired or wrong purpose")
        return data
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        raise HTTPException(
            status_code=403, detail="Invalid or expired access link"
        ) from None


def _make_route_token(
    email: str, purpose: str, expires_at: datetime, otp_id: str | None = None
) -> str:
    payload = {"email": email, "purpose": purpose, "exp": int(expires_at.timestamp())}
    if otp_id:
        payload["otp_id"] = otp_id
    return _route_token(payload)


def _validate_otp_record(
    db: Session, user: User, purpose: str, code: str, otp_id: str | None = None
) -> EmailOtp:
    now = _now()
    query = select(EmailOtp).where(
        EmailOtp.user_id == user.id,
        EmailOtp.purpose == purpose,
        EmailOtp.consumed_at.is_(None),
    )
    if otp_id:
        try:
            parsed_otp_id = uuid.UUID(otp_id)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=403, detail="Invalid or expired access link"
            ) from None
        query = query.where(EmailOtp.id == parsed_otp_id)
    record = db.scalar(query.order_by(EmailOtp.created_at.desc()).with_for_update())
    if (
        record is None
        or record.expires_at <= now
        or record.attempts >= settings.email_otp_max_attempts
    ):
        raise HTTPException(
            status_code=400, detail="Invalid or expired verification code"
        )
    submitted_hash = hmac.new(
        settings.csrf_secret_key.encode(), code.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(record.code_hash, submitted_hash):
        record.attempts += 1
        db.commit()
        raise HTTPException(
            status_code=400, detail="Invalid or expired verification code"
        )
    return record


def _issue_otp(db: Session, user: User, purpose: str) -> tuple[str, EmailOtp]:
    now = _now()
    latest_otp = db.scalar(
        select(EmailOtp)
        .where(EmailOtp.user_id == user.id, EmailOtp.purpose == purpose)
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
            settings.csrf_secret_key.encode(), code.encode(), hashlib.sha256
        ).hexdigest()
        if code_hash != previous_hash:
            break
    record = EmailOtp(
        user_id=user.id,
        purpose=purpose,
        code_hash=code_hash,
        expires_at=now + timedelta(minutes=settings.email_otp_expiry_minutes),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return code, record


def _send_otp(db: Session, user: User, purpose: str) -> str:
    code, record = _issue_otp(db, user, purpose)
    try:
        send_otp_email(recipient=user.email, code=code, purpose=purpose)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email delivery is temporarily unavailable. Please try again shortly.",
        ) from exc
    return _make_route_token(user.email, purpose, record.expires_at, str(record.id))


def _consume_otp(
    db: Session, user: User, purpose: str, code: str, otp_id: str | None = None
) -> EmailOtp:
    record = _validate_otp_record(db, user, purpose, code, otp_id)
    record.consumed_at = _now()
    return record


@router.post(
    "/register",
    response_model=FlowStartResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> FlowStartResponse:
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
        onboarding_status="pending",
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

    route_token = _send_otp(db, user, EMAIL_VERIFICATION)

    return FlowStartResponse(
        message="Account created. Verification code sent to your email.",
        route_token=route_token,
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

    token_data = _decode_route_token(payload.route_token, EMAIL_VERIFICATION)
    email = str(payload.email).strip().lower()
    if token_data.get("email") != email:
        raise HTTPException(status_code=403, detail="Invalid or expired access link")
    user = db.scalar(select(User).where(User.email == email))

    if user is None or user.is_email_verified:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired verification code",
        )

    _consume_otp(db, user, EMAIL_VERIFICATION, payload.code, token_data.get("otp_id"))
    user.is_email_verified = True

    _, raw_token = create_session(db, user, request)

    db.commit()
    set_session_cookie(response, raw_token)

    return AuthResponse(
        user=UserResponse.model_validate(user),
        csrf_token=generate_csrf_token(raw_token),
    )


@router.post("/resend-verification", response_model=FlowStartResponse)
@limiter.limit("3/10 minutes")
def resend_verification(
    payload: EmailRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> FlowStartResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if user is None or user.is_email_verified:
        raise HTTPException(
            status_code=400, detail="Unable to resend verification code"
        )
    token = _send_otp(db, user, EMAIL_VERIFICATION)
    return FlowStartResponse(
        message="A new verification code has been sent.", route_token=token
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


@router.post("/forgot-password", response_model=FlowStartResponse)
@limiter.limit("3/10 minutes")
def forgot_password(
    payload: EmailRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> FlowStartResponse:
    require_origin(request)

    user = db.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )

    if user is not None and user.is_active and user.is_email_verified:
        token = _send_otp(db, user, PASSWORD_RESET)
    else:
        token = _make_route_token(
            str(payload.email).strip().lower(),
            PASSWORD_RESET,
            _now() + timedelta(minutes=settings.email_otp_expiry_minutes),
        )
    return FlowStartResponse(
        message="If an eligible account exists, a password reset code has been sent.",
        route_token=token,
    )


@router.post("/route-access", response_model=RouteTokenResponse)
@limiter.limit("30/minute")
def validate_route_access(
    payload: RouteTokenRequest, request: Request, response: Response, db: DbSession
) -> RouteTokenResponse:
    require_origin(request)
    try:
        data = _decode_route_token(payload.token, EMAIL_VERIFICATION)
    except HTTPException:
        try:
            data = _decode_route_token(payload.token, PASSWORD_RESET)
        except HTTPException:
            data = _decode_route_token(payload.token, "password_reset_confirm")
    if data.get("otp_id"):
        try:
            otp_id = uuid.UUID(data["otp_id"])
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=403, detail="Invalid or expired access link"
            ) from None
        record = db.scalar(
            select(EmailOtp).where(
                EmailOtp.id == otp_id,
                EmailOtp.purpose == data["purpose"]
                if data["purpose"] in {EMAIL_VERIFICATION, PASSWORD_RESET}
                else EmailOtp.purpose == PASSWORD_RESET,
                EmailOtp.consumed_at.is_(None),
                EmailOtp.expires_at > _now(),
                EmailOtp.attempts < settings.email_otp_max_attempts,
            )
        )
        user = db.get(User, record.user_id) if record else None
        if record is None or user is None or user.email != data.get("email"):
            raise HTTPException(
                status_code=403, detail="Invalid or expired access link"
            )
    return RouteTokenResponse(valid=True, email=data["email"], purpose=data["purpose"])


@router.post("/verify-password-reset", response_model=FlowStartResponse)
@limiter.limit("10/minute")
def verify_password_reset(
    payload: VerifyResetOtpRequest, request: Request, response: Response, db: DbSession
) -> FlowStartResponse:
    require_origin(request)
    data = _decode_route_token(payload.route_token, PASSWORD_RESET)
    email = str(payload.email).strip().lower()
    if data.get("email") != email:
        raise HTTPException(status_code=403, detail="Invalid or expired access link")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not user.is_email_verified:
        raise HTTPException(
            status_code=400, detail="Invalid or expired verification code"
        )
    record = _validate_otp_record(
        db, user, PASSWORD_RESET, payload.code, data.get("otp_id")
    )
    token = _make_route_token(
        email, "password_reset_confirm", record.expires_at, str(record.id)
    )
    return FlowStartResponse(message="Verification successful.", route_token=token)


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit("5/10 minutes")
def reset_password(
    payload: ResetPasswordRequest, request: Request, response: Response, db: DbSession
) -> MessageResponse:
    require_origin(request)
    data = _decode_route_token(payload.route_token, "password_reset_confirm")
    email = data.get("email", "")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not user.is_email_verified:
        raise HTTPException(status_code=400, detail="Invalid or expired reset access")
    try:
        otp_id = uuid.UUID(data["otp_id"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(
            status_code=403, detail="Invalid or expired reset access"
        ) from None
    record = db.scalar(
        select(EmailOtp)
        .where(
            EmailOtp.id == otp_id,
            EmailOtp.user_id == user.id,
            EmailOtp.purpose == PASSWORD_RESET,
            EmailOtp.consumed_at.is_(None),
        )
        .with_for_update()
    )
    if (
        record is None
        or record.expires_at <= _now()
        or record.attempts >= settings.email_otp_max_attempts
    ):
        raise HTTPException(status_code=403, detail="Invalid or expired reset access")
    record.consumed_at = _now()
    user.password_hash = hash_password(payload.new_password)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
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
