from __future__ import annotations
from datetime import datetime, timedelta, timezone
import uuid
import secrets
from typing import Annotated
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy import String, case, func, select, text
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user, get_current_session, require_csrf
from app.core.config import settings
from app.core.limiter import limiter
from app.core.security import hash_password
from app.core.security import (
    decrypt_admin_mfa_secret,
    encrypt_admin_mfa_secret,
    generate_totp_secret,
    verify_totp_code,
)
from app.models.user_session import UserSession
from pydantic import BaseModel, EmailStr, Field
import urllib.parse
import base64
from io import BytesIO
from app.db.session import get_db
from app.models.security_incident import SecurityIncident
from app.models.user import User
from app.llm.queries import get_usage_summary
from app.api.auth import _send_otp, _consume_otp, PASSWORD_RESET

router = APIRouter(prefix="/admin", tags=["Admin"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin_role(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user


def require_admin(
    user: Annotated[User, Depends(require_admin_role)],
    session: Annotated[UserSession, Depends(get_current_session)],
) -> User:
    verified_at = session.admin_mfa_verified_at
    if not user.admin_mfa_enabled:
        raise HTTPException(status_code=428, detail="Administrator MFA setup required")
    if verified_at is None:
        raise HTTPException(
            status_code=403, detail="Administrator MFA verification required"
        )
    age = (datetime.now(timezone.utc) - verified_at).total_seconds()
    if age > settings.admin_mfa_session_minutes * 60:
        session.admin_mfa_verified_at = None
        raise HTTPException(
            status_code=403, detail="Administrator MFA verification expired"
        )
    return user


class AdminBootstrapRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


@router.post("/bootstrap", status_code=201)
@limiter.limit("3/hour")
def bootstrap_admin(
    payload: AdminBootstrapRequest,
    request: Request,
    response: Response,
    db: DbSession,
    bootstrap_secret: Annotated[
        str | None, Header(alias="X-Admin-Bootstrap-Secret")
    ] = None,
):
    """Create the first platform administrator using a one-time deployment secret."""
    configured_secret = settings.admin_bootstrap_secret.strip()
    if len(configured_secret) < 32:
        raise HTTPException(
            status_code=503,
            detail="Administrator bootstrap is not configured",
        )
    if not bootstrap_secret or not secrets.compare_digest(
        bootstrap_secret, configured_secret
    ):
        raise HTTPException(status_code=401, detail="Invalid bootstrap credentials")

    allowed_emails = {
        item.strip().lower()
        for item in settings.admin_emails.split(",")
        if item.strip()
    }
    email = str(payload.email).strip().lower()
    if not allowed_emails or email not in allowed_emails:
        raise HTTPException(
            status_code=403,
            detail="Email address is not in the administrator allowlist",
        )

    # Serialize concurrent first-admin requests on PostgreSQL. The lock is
    # transaction-scoped and does not affect normal authentication requests.
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(741928361)"))

    existing_admin = db.scalar(select(User.id).where(User.role == "admin").limit(1))
    if existing_admin is not None:
        raise HTTPException(status_code=409, detail="An administrator already exists")

    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if user is None:
        user = User(
            full_name=payload.full_name.strip(),
            email=email,
            password_hash=hash_password(payload.password),
            is_email_verified=True,
            role="admin",
            admin_mfa_enabled=False,
        )
        db.add(user)
    else:
        # Promote an explicitly allowlisted existing account without changing
        # its password or creating a workspace.
        user.role = "admin"
        user.is_email_verified = True
        user.admin_mfa_enabled = False
        user.admin_mfa_secret = None
        user.admin_mfa_pending_secret = None

    try:
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Platform administrator created successfully. Sign in and configure MFA.",
        "user_id": str(user.id),
        "email": user.email,
        "role": user.role,
    }


class TotpCodeRequest(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class SecurityIncidentStatusRequest(BaseModel):
    status: str = Field(pattern=r"^(new|reviewing|resolved|false_positive)$")


@router.get("/mfa/status")
def admin_mfa_status(
    user: Annotated[User, Depends(require_admin_role)],
    session: Annotated[UserSession, Depends(get_current_session)],
):
    verified_at = session.admin_mfa_verified_at
    verified = bool(
        user.admin_mfa_enabled
        and verified_at
        and (datetime.now(timezone.utc) - verified_at).total_seconds()
        <= settings.admin_mfa_session_minutes * 60
    )
    return {
        "is_admin": True,
        "mfa_enabled": user.admin_mfa_enabled,
        "mfa_verified": verified,
    }


@router.post("/account/password/request")
@limiter.limit("3/10 minutes")
def request_admin_password_reset(
    request: Request,
    response: Response,
    user: Annotated[User, Depends(require_admin_role)],
    _session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    """Send a password-reset OTP to the currently authenticated administrator."""
    _send_otp(db, user, PASSWORD_RESET)
    return {
        "message": "A password reset code has been sent to your administrator email."
    }


class AdminPasswordResetRequest(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=12, max_length=128)


@router.post("/account/password/confirm")
@limiter.limit("5/10 minutes")
def confirm_admin_password_reset(
    payload: AdminPasswordResetRequest,
    request: Request,
    response: Response,
    user: Annotated[User, Depends(require_admin_role)],
    session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    _consume_otp(db, user, PASSWORD_RESET, payload.code)
    user.password_hash = hash_password(payload.new_password)
    db.query(UserSession).filter(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).update({UserSession.revoked_at: datetime.now(timezone.utc)})
    db.commit()
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.secure_cookies,
        samesite=settings.session_cookie_samesite,
    )
    return {"message": "Password updated. Please sign in again."}


@router.post("/mfa/replace/setup")
def setup_admin_mfa_replacement(
    user: Annotated[User, Depends(require_admin)],
    _csrf_session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    """Stage a replacement secret; the active authenticator remains valid until confirmation."""
    if not user.admin_mfa_enabled or not user.admin_mfa_secret:
        raise HTTPException(
            status_code=428, detail="Administrator MFA is not configured"
        )
    secret = generate_totp_secret()
    user.admin_mfa_pending_secret = encrypt_admin_mfa_secret(secret)
    db.commit()
    label = urllib.parse.quote(f"AI Workspace Copilot:{user.email}")
    uri = f"otpauth://totp/{label}?secret={secret}&issuer=AI%20Workspace%20Copilot&algorithm=SHA1&digits=6&period=30"
    import qrcode

    image = qrcode.make(uri)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    qr_data_url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode(
        "ascii"
    )
    return {"secret": secret, "otpauth_uri": uri, "qr_code_data_url": qr_data_url}


@router.post("/mfa/replace/verify")
@limiter.limit("5/minute")
def verify_admin_mfa_replacement(
    request: Request,
    response: Response,
    payload: TotpCodeRequest,
    user: Annotated[User, Depends(require_admin)],
    session: Annotated[UserSession, Depends(get_current_session)],
    _csrf_session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    if not user.admin_mfa_pending_secret:
        raise HTTPException(
            status_code=400, detail="Start authenticator replacement first"
        )
    try:
        pending_secret = decrypt_admin_mfa_secret(user.admin_mfa_pending_secret)
    except ValueError as exc:
        raise HTTPException(
            status_code=500, detail="Pending MFA configuration error"
        ) from exc
    if not verify_totp_code(pending_secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid new authenticator code")
    user.admin_mfa_secret = user.admin_mfa_pending_secret
    user.admin_mfa_pending_secret = None
    session.admin_mfa_verified_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "verified": True,
        "mfa_enabled": True,
        "message": "Authenticator replaced successfully.",
    }


@router.post("/mfa/setup")
def setup_admin_mfa(
    user: Annotated[User, Depends(require_admin_role)],
    session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    if user.admin_mfa_enabled:
        raise HTTPException(
            status_code=409,
            detail="Administrator MFA is already enabled. Contact an operator to reset it.",
        )
    secret = generate_totp_secret()
    user.admin_mfa_secret = encrypt_admin_mfa_secret(secret)
    user.admin_mfa_enabled = False
    session.admin_mfa_verified_at = None
    db.commit()
    label = urllib.parse.quote(f"AI Workspace Copilot:{user.email}")
    uri = f"otpauth://totp/{label}?secret={secret}&issuer=AI%20Workspace%20Copilot&algorithm=SHA1&digits=6&period=30"
    import qrcode

    image = qrcode.make(uri)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    qr_data_url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode(
        "ascii"
    )
    return {"secret": secret, "otpauth_uri": uri, "qr_code_data_url": qr_data_url}


@router.post("/mfa/verify")
@limiter.limit("5/minute")
def verify_admin_mfa(
    request: Request,
    response: Response,
    payload: TotpCodeRequest,
    user: Annotated[User, Depends(require_admin_role)],
    session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    if not user.admin_mfa_secret:
        raise HTTPException(status_code=400, detail="Set up administrator MFA first")
    try:
        secret = decrypt_admin_mfa_secret(user.admin_mfa_secret)
    except ValueError:
        raise HTTPException(
            status_code=500, detail="Administrator MFA configuration error"
        )
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authentication code")
    user.admin_mfa_enabled = True
    session.admin_mfa_verified_at = datetime.now(timezone.utc)
    db.commit()
    return {"verified": True, "mfa_enabled": True}


@router.post("/mfa/challenge")
@limiter.limit("5/minute")
def challenge_admin_mfa(
    request: Request,
    response: Response,
    payload: TotpCodeRequest,
    user: Annotated[User, Depends(require_admin_role)],
    session: Annotated[UserSession, Depends(require_csrf)],
    db: DbSession,
):
    if not user.admin_mfa_enabled or not user.admin_mfa_secret:
        raise HTTPException(status_code=428, detail="Administrator MFA setup required")
    try:
        secret = decrypt_admin_mfa_secret(user.admin_mfa_secret)
    except ValueError:
        raise HTTPException(
            status_code=500, detail="Administrator MFA configuration error"
        )
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authentication code")
    session.admin_mfa_verified_at = datetime.now(timezone.utc)
    db.commit()
    return {"verified": True}


@router.get("/overview")
def admin_overview(
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
):
    from app.models.workspace import Workspace
    from app.models.support_ticket import SupportTicket
    from app.models.user import User as UserModel

    return {
        "total_users": int(db.scalar(select(func.count(UserModel.id))) or 0),
        "total_workspaces": int(db.scalar(select(func.count(Workspace.id))) or 0),
        "total_tickets": int(db.scalar(select(func.count(SupportTicket.id))) or 0),
        "total_security_incidents": int(
            db.scalar(select(func.count(SecurityIncident.id))) or 0
        ),
    }


@router.get("/security/incidents")
def list_security_incidents(
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
    limit: int = Query(100, ge=1, le=500),
    status: str | None = None,
):
    query = (
        select(SecurityIncident)
        .order_by(SecurityIncident.created_at.desc())
        .limit(limit)
    )
    if status:
        query = query.where(SecurityIncident.status == status)
    rows = db.scalars(query).all()
    return [
        {
            "id": str(row.id),
            "user_id": str(row.user_id) if row.user_id else None,
            "ticket_id": str(row.ticket_id) if row.ticket_id else None,
            "category": row.category,
            "severity": row.severity,
            "source": row.detection_source,
            "reason": row.detection_reason,
            "excerpt": row.sanitized_excerpt,
            "status": row.status,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.patch("/security/incidents/{incident_id}")
def update_security_incident(
    incident_id: uuid.UUID,
    payload: SecurityIncidentStatusRequest,
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
    _csrf_session: Annotated[UserSession, Depends(require_csrf)],
):
    state = payload.status
    row = db.get(SecurityIncident, incident_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Security incident not found")
    row.status = state
    db.commit()
    return {"id": str(row.id), "status": row.status}


def _llm_usage_feature_expression(LLMUsage):
    """Classify an invocation from persisted, source-owned usage metadata."""
    workflow = func.lower(LLMUsage.workflow)
    agent = func.lower(LLMUsage.agent_name)
    operation = func.lower(LLMUsage.operation)
    modality = func.lower(LLMUsage.modality)
    return case(
        (
            (operation.like("%email%summary%")) | (agent.like("%email%summary%")),
            "Email Summarization",
        ),
        (
            (modality.like("%embedding%"))
            | (operation.like("%embedding%"))
            | (agent.like("%embedding%")),
            "Embeddings",
        ),
        (
            (workflow.like("%automation%")) | (agent.like("%automation%")),
            "Automation",
        ),
        (
            (workflow.like("%ticket_chat%"))
            | (operation.like("%tool_selection%"))
            | (agent.like("%tools_agent%")),
            "Ticket Chat",
        ),
        (
            (workflow.like("%support_resolution%"))
            | (agent.like("%support_resolution%")),
            "Support Resolution",
        ),
        (
            (workflow.like("%ticket_intelligence%"))
            | (agent.like("%ticket_intelligence%")),
            "Ticket Intelligence",
        ),
        else_="Other",
    )


@router.get("/llm-usage")
def admin_llm_usage(
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
    days: int = Query(30, ge=1, le=365),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    from app.models.llm_usage import LLMUsage

    summary = get_usage_summary(db)
    daily = db.execute(
        select(
            func.date(LLMUsage.created_at),
            func.sum(LLMUsage.input_tokens),
            func.sum(LLMUsage.output_tokens),
            func.sum(LLMUsage.total_tokens),
            func.sum(LLMUsage.estimated_cost_usd),
        )
        .where(LLMUsage.created_at >= since)
        .group_by(func.date(LLMUsage.created_at))
        .order_by(func.date(LLMUsage.created_at))
    ).all()
    summary["period_days"] = days
    summary["daily"] = [
        {
            "date": str(row[0]),
            "input_tokens": int(row[1] or 0),
            "output_tokens": int(row[2] or 0),
            "total_tokens": int(row[3] or 0),
            "estimated_cost_usd": float(row[4]) if row[4] is not None else None,
        }
        for row in daily
    ]
    # Reuse one SQL expression for SELECT/GROUP BY/ORDER BY. Constructing
    # date_trunc("month", ...) three times creates distinct bind parameters;
    # PostgreSQL then treats the grouping expression as different from SELECT.
    month_bucket = func.date_trunc("month", LLMUsage.created_at)
    monthly = db.execute(
        select(
            month_bucket.label("month"),
            func.sum(LLMUsage.input_tokens),
            func.sum(LLMUsage.output_tokens),
            func.sum(LLMUsage.total_tokens),
            func.sum(LLMUsage.estimated_cost_usd),
            func.count(LLMUsage.id),
        )
        .group_by(month_bucket)
        .order_by(month_bucket.desc())
        .limit(12)
    ).all()
    monthly = list(reversed(monthly))
    summary["monthly"] = [
        {
            "month": row[0].strftime("%Y-%m"),
            "input_tokens": int(row[1] or 0),
            "output_tokens": int(row[2] or 0),
            "total_tokens": int(row[3] or 0),
            "estimated_cost_usd": float(row[4]) if row[4] is not None else None,
            "invocations": int(row[5] or 0),
        }
        for row in monthly
    ]
    per_ticket_usage = (
        select(
            LLMUsage.ticket_id.label("ticket_id"),
            func.coalesce(func.sum(LLMUsage.total_tokens), 0).label("total_tokens"),
            func.sum(LLMUsage.estimated_cost_usd).label("estimated_cost_usd"),
            func.count(LLMUsage.id).label("llm_calls"),
            func.count(LLMUsage.id)
            .filter(
                LLMUsage.status == "succeeded",
                LLMUsage.input_tokens.is_not(None),
                LLMUsage.estimated_cost_usd.is_(None),
            )
            .label("unpriced_calls"),
        )
        .where(LLMUsage.ticket_id.is_not(None), LLMUsage.created_at >= since)
        .group_by(LLMUsage.ticket_id)
        .subquery()
    )
    ticket_totals = db.execute(
        select(
            func.count(per_ticket_usage.c.ticket_id),
            func.avg(per_ticket_usage.c.total_tokens),
            func.avg(per_ticket_usage.c.estimated_cost_usd).filter(
                per_ticket_usage.c.unpriced_calls == 0
            ),
            func.avg(per_ticket_usage.c.llm_calls),
        ).select_from(per_ticket_usage)
    ).one()
    summary["ticket_efficiency"] = {
        "tickets_with_usage": int(ticket_totals[0] or 0),
        "average_tokens_per_ticket": round(float(ticket_totals[1] or 0)),
        "average_cost_per_ticket_usd": float(ticket_totals[2])
        if ticket_totals[2] is not None
        else None,
        "average_calls_per_ticket": round(float(ticket_totals[3] or 0), 2),
    }
    return summary


@router.get("/llm-usage/tickets")
def admin_llm_usage_tickets(
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    days: int | None = Query(None, ge=1, le=3650),
):
    """Return every ticket with its associated LLM usage, including zero-usage tickets."""
    from app.models.support_ticket import SupportTicket
    from app.models.llm_usage import LLMUsage

    filters = []
    if days is not None:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        filters.append(SupportTicket.created_at >= since)
    if search:
        term = f"%{search.strip()}%"
        filters.append(
            (SupportTicket.subject.ilike(term))
            | (SupportTicket.id.cast(String).ilike(term))
        )
    base = (
        select(
            SupportTicket.id,
            SupportTicket.subject,
            SupportTicket.status,
            SupportTicket.created_at,
            func.count(LLMUsage.id).label("llm_calls"),
            func.coalesce(func.sum(LLMUsage.input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(LLMUsage.output_tokens), 0).label("output_tokens"),
            func.coalesce(func.sum(LLMUsage.total_tokens), 0).label("total_tokens"),
            func.sum(LLMUsage.estimated_cost_usd).label("estimated_cost_usd"),
            func.count(LLMUsage.id)
            .filter(
                LLMUsage.status == "succeeded",
                LLMUsage.input_tokens.is_not(None),
                LLMUsage.estimated_cost_usd.is_(None),
            )
            .label("unpriced_calls"),
        )
        .outerjoin(LLMUsage, LLMUsage.ticket_id == SupportTicket.id)
        .where(*filters)
        .group_by(
            SupportTicket.id,
            SupportTicket.subject,
            SupportTicket.status,
            SupportTicket.created_at,
        )
    )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        base.order_by(SupportTicket.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    page_ticket_ids = [row.id for row in rows]
    feature_by_ticket: dict[str, list[dict[str, object]]] = {}
    if page_ticket_ids:
        feature_expr = _llm_usage_feature_expression(LLMUsage)
        feature_rows = db.execute(
            select(
                LLMUsage.ticket_id,
                feature_expr.label("feature"),
                func.count(LLMUsage.id).label("calls"),
                func.coalesce(func.sum(LLMUsage.input_tokens), 0).label("input_tokens"),
                func.coalesce(func.sum(LLMUsage.output_tokens), 0).label(
                    "output_tokens"
                ),
                func.coalesce(func.sum(LLMUsage.total_tokens), 0).label("total_tokens"),
                func.sum(LLMUsage.estimated_cost_usd).label("estimated_cost_usd"),
            )
            .where(LLMUsage.ticket_id.in_(page_ticket_ids))
            .group_by(LLMUsage.ticket_id, feature_expr)
            .order_by(LLMUsage.ticket_id, feature_expr)
        ).all()
        for feature_row in feature_rows:
            feature_by_ticket.setdefault(str(feature_row.ticket_id), []).append(
                {
                    "feature": feature_row.feature,
                    "calls": int(feature_row.calls or 0),
                    "input_tokens": int(feature_row.input_tokens or 0),
                    "output_tokens": int(feature_row.output_tokens or 0),
                    "total_tokens": int(feature_row.total_tokens or 0),
                    "estimated_cost_usd": float(feature_row.estimated_cost_usd)
                    if feature_row.estimated_cost_usd is not None
                    else None,
                }
            )
    return {
        "items": [
            {
                "ticket_id": str(row.id),
                "subject": row.subject,
                "status": row.status,
                "created_at": row.created_at.isoformat(),
                "llm_calls": int(row.llm_calls or 0),
                "input_tokens": int(row.input_tokens or 0),
                "output_tokens": int(row.output_tokens or 0),
                "total_tokens": int(row.total_tokens or 0),
                "estimated_cost_usd": float(row.estimated_cost_usd)
                if row.estimated_cost_usd is not None
                else None,
                "unpriced_calls": int(row.unpriced_calls or 0),
                "feature_breakdown": feature_by_ticket.get(str(row.id), []),
            }
            for row in rows
        ],
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "pages": (int(total) + page_size - 1) // page_size,
    }


@router.get("/llm-usage/tickets/{ticket_id}")
def admin_llm_usage_ticket_detail(
    ticket_id: uuid.UUID,
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
):
    from app.models.support_ticket import SupportTicket
    from app.models.llm_usage import LLMUsage
    from app.llm.usage_classification import (
        classify_usage_feature,
        classify_usage_operation,
    )

    ticket = db.get(SupportTicket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    rows = db.scalars(
        select(LLMUsage)
        .where(LLMUsage.ticket_id == ticket_id)
        .order_by(LLMUsage.created_at.asc())
    ).all()
    feature_totals: dict[str, dict[str, object]] = {}
    operation_totals: dict[str, dict[str, object]] = {}
    calls = []
    for row in rows:
        feature = classify_usage_feature(
            workflow=row.workflow,
            agent_name=row.agent_name,
            operation=row.operation,
            modality=row.modality,
        )
        operation_label = classify_usage_operation(
            operation=row.operation, modality=row.modality
        )
        operation_total = operation_totals.setdefault(
            operation_label,
            {
                "operation": operation_label,
                "raw_operation": row.operation,
                "calls": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "priced_calls": 0,
            },
        )
        operation_total["calls"] = int(operation_total["calls"]) + 1
        operation_total["input_tokens"] = int(operation_total["input_tokens"]) + int(
            row.input_tokens or 0
        )
        operation_total["output_tokens"] = int(operation_total["output_tokens"]) + int(
            row.output_tokens or 0
        )
        operation_total["total_tokens"] = int(operation_total["total_tokens"]) + int(
            row.total_tokens or 0
        )
        if row.estimated_cost_usd is not None:
            operation_total["estimated_cost_usd"] = float(
                operation_total["estimated_cost_usd"]
            ) + float(row.estimated_cost_usd)
            operation_total["priced_calls"] = int(operation_total["priced_calls"]) + 1
        total = feature_totals.setdefault(
            feature,
            {
                "feature": feature,
                "calls": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "priced_calls": 0,
            },
        )
        total["calls"] = int(total["calls"]) + 1
        total["input_tokens"] = int(total["input_tokens"]) + int(row.input_tokens or 0)
        total["output_tokens"] = int(total["output_tokens"]) + int(
            row.output_tokens or 0
        )
        total["total_tokens"] = int(total["total_tokens"]) + int(row.total_tokens or 0)
        if row.estimated_cost_usd is not None:
            total["estimated_cost_usd"] = float(total["estimated_cost_usd"]) + float(
                row.estimated_cost_usd
            )
            total["priced_calls"] = int(total["priced_calls"]) + 1
        calls.append(
            {
                "id": str(row.id),
                "feature": feature,
                "operation_label": operation_label,
                "execution_id": str(row.execution_id) if row.execution_id else None,
                "created_at": row.created_at.isoformat(),
                "provider": row.provider,
                "model": row.model,
                "workflow": row.workflow,
                "agent_name": row.agent_name,
                "operation": row.operation,
                "input_tokens": row.input_tokens,
                "output_tokens": row.output_tokens,
                "total_tokens": row.total_tokens,
                "estimated_cost_usd": float(row.estimated_cost_usd)
                if row.estimated_cost_usd is not None
                else None,
                "latency_ms": row.latency_ms,
                "status": row.status,
                "prompt_components": (row.metadata_json or {}).get("prompt_components"),
            }
        )
    return {
        "ticket": {
            "ticket_id": str(ticket.id),
            "subject": ticket.subject,
            "status": ticket.status,
            "created_at": ticket.created_at.isoformat(),
        },
        "feature_breakdown": sorted(
            feature_totals.values(), key=lambda item: str(item["feature"])
        ),
        "operation_breakdown": sorted(
            operation_totals.values(), key=lambda item: str(item["operation"])
        ),
        "calls": calls,
    }


# Centralized feature usage limits and user access entitlements.
class UsageLimitsUpdate(BaseModel):
    limits: dict[str, int]


class UserAccessUpdate(BaseModel):
    unlimited_access: bool = False
    limit_overrides: dict[str, int] = Field(default_factory=dict)
    note: str | None = Field(default=None, max_length=500)


@router.get("/usage-limits")
def get_admin_usage_limits(
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
):
    from app.services.usage_limits import DEFAULT_LIMITS, get_limit_configuration
    from app.models.user import User as UserModel

    return {
        "limits": get_limit_configuration(db),
        "defaults": DEFAULT_LIMITS,
        "users": [
            {"id": str(row.id), "email": row.email, "full_name": row.full_name}
            for row in db.scalars(
                select(UserModel)
                .where(UserModel.role != "admin")
                .order_by(UserModel.email)
            ).all()
        ],
        "timezone": "UTC",
        "reset_policy": "Daily limits reset at 00:00 UTC.",
    }


@router.put("/usage-limits", dependencies=[Depends(require_csrf)])
def update_admin_usage_limits(
    payload: UsageLimitsUpdate,
    db: DbSession,
    admin: Annotated[User, Depends(require_admin)],
):
    from app.services.usage_limits import DEFAULT_LIMITS
    from app.models.usage_limits import UsageLimitConfig

    unknown = set(payload.limits) - set(DEFAULT_LIMITS)
    if unknown:
        raise HTTPException(
            422, f"Unknown usage limit keys: {', '.join(sorted(unknown))}"
        )
    if any(
        not isinstance(value, int) or value < 0 for value in payload.limits.values()
    ):
        raise HTTPException(422, "Usage limits must be non-negative integers.")
    if payload.limits.get("workspace_document_size_mb", 20) > 20:
        raise HTTPException(422, "The hard file-size ceiling is 20 MB.")
    if payload.limits.get("ticket_attachments_per_request", 1) not in {0, 1}:
        raise HTTPException(
            422,
            "The current upload API accepts one file per request; this setting must be 0 or 1.",
        )
    row = db.get(UsageLimitConfig, 1)
    if row is None:
        row = UsageLimitConfig(id=1, limits=dict(DEFAULT_LIMITS))
        db.add(row)
    current_limits = dict(row.limits or DEFAULT_LIMITS)
    row.limits = {**dict(DEFAULT_LIMITS), **current_limits, **payload.limits}
    row.updated_by = admin.id
    db.commit()
    return {"limits": row.limits, "timezone": "UTC"}


@router.get("/usage-limits/users/{user_id}")
def get_user_usage_access(
    user_id: uuid.UUID,
    db: DbSession,
    _admin: Annotated[User, Depends(require_admin)],
):
    from app.models.usage_limits import UserAccessGrant

    target = db.scalar(select(User).where(User.id == user_id, User.role != "admin"))
    if target is None:
        raise HTTPException(404, "User not found.")
    grant = db.scalar(select(UserAccessGrant).where(UserAccessGrant.user_id == user_id))
    return {
        "user": {
            "id": str(target.id),
            "email": target.email,
            "full_name": target.full_name,
        },
        "unlimited_access": bool(grant and grant.unlimited_access),
        "limit_overrides": dict(grant.limit_overrides or {}) if grant else {},
        "note": grant.note if grant else None,
    }


@router.put("/usage-limits/users/{user_id}", dependencies=[Depends(require_csrf)])
def update_user_usage_access(
    user_id: uuid.UUID,
    payload: UserAccessUpdate,
    db: DbSession,
    admin: Annotated[User, Depends(require_admin)],
):
    from app.models.usage_limits import UserAccessGrant
    from app.services.usage_limits import DEFAULT_LIMITS

    target = db.scalar(select(User).where(User.id == user_id, User.role != "admin"))
    if target is None:
        raise HTTPException(404, "User not found.")
    unknown = set(payload.limit_overrides) - set(DEFAULT_LIMITS)
    if unknown or any(
        not isinstance(v, int) or v < 0 for v in payload.limit_overrides.values()
    ):
        raise HTTPException(
            422, "Overrides must use known limit keys and non-negative integers."
        )
    grant = db.scalar(
        select(UserAccessGrant)
        .where(UserAccessGrant.user_id == user_id)
        .with_for_update()
    )
    if grant is None:
        grant = UserAccessGrant(user_id=user_id)
        db.add(grant)
    grant.unlimited_access = payload.unlimited_access
    grant.limit_overrides = payload.limit_overrides
    grant.note = payload.note
    grant.granted_by = admin.id
    db.commit()
    return {
        "user_id": str(user_id),
        "unlimited_access": grant.unlimited_access,
        "limit_overrides": grant.limit_overrides,
        "note": grant.note,
    }


@router.get("/usage-limits/me")
def get_my_usage_limits(
    db: DbSession,
    user: CurrentUser,
):
    from app.services.usage_limits import user_usage_summary

    if user.role == "admin":
        raise HTTPException(
            403, "Workspace access is not available to administrator accounts."
        )
    return user_usage_summary(db, user.id)
