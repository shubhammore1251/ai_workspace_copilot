import hashlib
import hmac
import secrets
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.integration_credential import IntegrationCredential


def secret_digest(secret: str) -> str:
    """Return a one-way verifier for a generated integration secret."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def create_credentials() -> tuple[str, str, str]:
    client_id = "awc_" + secrets.token_urlsafe(18)
    client_secret = "awcs_" + secrets.token_urlsafe(40)
    return client_id, client_secret, secret_digest(client_secret)


def authenticate_webhook(request: Request, db: Session) -> IntegrationCredential:
    """Authenticate a webhook using only its client ID and client secret headers.

    The raw secret is never stored. Since integration secrets are generated with
    high entropy, a SHA-256 verifier is appropriate for checking these tokens.
    HTTPS is required because the secret is sent with each request.
    """
    client_id = request.headers.get("X-Client-ID", "").strip()
    client_secret = request.headers.get("X-Client-Secret", "")
    if not client_id or not client_secret:
        raise HTTPException(status_code=401, detail="Missing integration credentials")

    credential = db.scalar(
        select(IntegrationCredential).where(
            IntegrationCredential.client_id == client_id,
            IntegrationCredential.status == "active",
            IntegrationCredential.revoked_at.is_(None),
        )
    )
    if credential is None:
        # Keep the response generic to avoid revealing whether a client ID exists.
        raise HTTPException(status_code=401, detail="Invalid integration credentials")

    supplied_digest = secret_digest(client_secret)
    if not hmac.compare_digest(credential.secret_hash, supplied_digest):
        raise HTTPException(status_code=401, detail="Invalid integration credentials")

    credential.last_used_at = datetime.now(timezone.utc)
    return credential
