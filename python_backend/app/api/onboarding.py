import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Annotated

from app.api.dependencies import get_current_user, require_csrf
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse

router = APIRouter(prefix="/onboarding", tags=["Onboarding"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
DEBUG_TOKEN_TTL_SECONDS = 300


def _debug_signature(payload: str) -> str:
    return hmac.new(
        settings.csrf_secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@router.get("/status")
def onboarding_status(user: CurrentUser) -> dict[str, str]:
    return {"status": user.onboarding_status}


@router.post("/complete", response_model=MessageResponse)
def complete_onboarding(
    db: DbSession, user: CurrentUser, _session=Depends(require_csrf)
) -> MessageResponse:
    if user.role == "admin":
        raise HTTPException(
            403, "Onboarding is not available to administrator accounts"
        )
    if user.onboarding_status == "pending":
        user.onboarding_status = "completed"
        db.commit()
    return MessageResponse(message="Onboarding completed")


@router.post("/skip", response_model=MessageResponse)
def skip_onboarding(
    db: DbSession, user: CurrentUser, _session=Depends(require_csrf)
) -> MessageResponse:
    if user.role == "admin":
        raise HTTPException(
            403, "Onboarding is not available to administrator accounts"
        )
    if user.onboarding_status == "pending":
        user.onboarding_status = "skipped"
        db.commit()
    return MessageResponse(message="Onboarding skipped")


@router.post("/debug-token")
def issue_debug_token(
    user: CurrentUser, _session=Depends(require_csrf)
) -> dict[str, str]:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    expires = int(datetime.now(timezone.utc).timestamp()) + DEBUG_TOKEN_TTL_SECONDS
    payload = f"{user.id}|{expires}|{secrets.token_urlsafe(12)}"
    token = f"{payload.encode('utf-8').hex()}.{_debug_signature(payload)}"
    return {"token": token, "expires_in": str(DEBUG_TOKEN_TTL_SECONDS)}


@router.get("/debug-access")
def validate_debug_access(
    user: CurrentUser,
    token: str = Query(min_length=20, max_length=2048),
) -> dict[str, bool]:
    if user is None or user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    try:
        encoded, signature = token.split(".", 1)
        payload = bytes.fromhex(encoded).decode("utf-8")
        user_id, expires, _nonce = payload.split("|", 2)
        valid = (
            user_id == str(user.id)
            and int(expires) > int(datetime.now(timezone.utc).timestamp())
            and hmac.compare_digest(_debug_signature(payload), signature)
        )
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise HTTPException(401, "Debug access token is invalid or expired")
    return {"authorized": True}
