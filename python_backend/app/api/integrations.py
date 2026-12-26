import json
import uuid
from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from app.api.dependencies import get_current_workspace_user, require_csrf
from app.db.session import get_db
from app.models.user import User
from app.models.integration_credential import IntegrationCredential
from app.schemas.integrations import (
    IntegrationCredentialCreate,
    IntegrationCredentialCreated,
    IntegrationCredentialResponse,
    WebhookIngestResponse,
    WebhookTicketPayload,
)
from app.services.integration_auth import authenticate_webhook, create_credentials
from app.services.external_ticket_ingestion import persist_external_ticket

router = APIRouter(prefix="/integrations", tags=["External Integrations"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_workspace_user)]


@router.post(
    "/credentials",
    response_model=IntegrationCredentialCreated,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
def create_integration_credential(
    payload: IntegrationCredentialCreate, user: CurrentUser, db: DbSession
):
    client_id, client_secret, digest = create_credentials()
    credential = IntegrationCredential(
        user_id=user.id,
        name=payload.name.strip(),
        client_id=client_id,
        secret_hash=digest,
    )
    db.add(credential)
    db.commit()
    db.refresh(credential)
    return IntegrationCredentialCreated(
        id=credential.id,
        name=credential.name,
        client_id=client_id,
        client_secret=client_secret,
        created_at=credential.created_at,
        signing_instructions="Send X-Client-ID and X-Client-Secret headers over HTTPS. The secret is shown only once; store it in your backend environment or secret manager.",
    )


@router.get("/credentials", response_model=list[IntegrationCredentialResponse])
def list_integration_credentials(user: CurrentUser, db: DbSession):
    return db.scalars(
        select(IntegrationCredential)
        .where(IntegrationCredential.user_id == user.id)
        .order_by(IntegrationCredential.created_at.desc())
    ).all()


@router.post(
    "/credentials/{credential_id}/rotate",
    response_model=IntegrationCredentialCreated,
    dependencies=[Depends(require_csrf)],
)
def rotate_integration_credential(
    credential_id: uuid.UUID, user: CurrentUser, db: DbSession
):
    credential = db.scalar(
        select(IntegrationCredential).where(
            IntegrationCredential.id == credential_id,
            IntegrationCredential.user_id == user.id,
        )
    )
    if credential is None:
        raise HTTPException(404, "Credential not found")
    client_id, client_secret, digest = create_credentials()
    credential.client_id = client_id
    credential.secret_hash = digest
    credential.status = "active"
    credential.revoked_at = None
    db.commit()
    db.refresh(credential)
    return IntegrationCredentialCreated(
        id=credential.id,
        name=credential.name,
        client_id=client_id,
        client_secret=client_secret,
        created_at=credential.created_at,
        signing_instructions="Send X-Client-ID and X-Client-Secret headers over HTTPS. The secret is shown only once; store it in your backend environment or secret manager.",
    )


@router.delete(
    "/credentials/{credential_id}",
    status_code=204,
    dependencies=[Depends(require_csrf)],
)
def revoke_integration_credential(
    credential_id: uuid.UUID, user: CurrentUser, db: DbSession
):
    credential = db.scalar(
        select(IntegrationCredential).where(
            IntegrationCredential.id == credential_id,
            IntegrationCredential.user_id == user.id,
        )
    )
    if credential is None:
        raise HTTPException(404, "Credential not found")
    credential.status = "revoked"
    credential.revoked_at = datetime.now(timezone.utc)
    db.commit()


@router.post("/webhooks/tickets", response_model=WebhookIngestResponse, status_code=202)
async def receive_ticket_webhook(request: Request, db: DbSession):
    # Reject declared oversized payloads before reading, then enforce the same
    # limit while streaming so missing/incorrect Content-Length cannot bypass it.
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > 256_000:
                raise HTTPException(413, "Webhook payload exceeds 256 KB")
        except ValueError as exc:
            raise HTTPException(400, "Invalid Content-Length header") from exc

    credential = authenticate_webhook(request, db)
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > 256_000:
            raise HTTPException(413, "Webhook payload exceeds 256 KB")
        chunks.append(chunk)
    body = b"".join(chunks)
    try:
        payload = WebhookTicketPayload.model_validate_json(body)
    except Exception as exc:
        raise HTTPException(422, "Invalid ticket webhook payload") from exc
    # Database writes and job dispatch block, so keep them off the event loop.
    outcome, ticket, reason = await run_in_threadpool(
        persist_external_ticket,
        db,
        user_id=credential.user_id,
        source=payload.source,
        external_id=payload.external_ticket_id,
        customer_email=payload.customer_email,
        subject=payload.subject,
        body=payload.body,
        event_source=payload.source,
        external_ticket_id=payload.external_ticket_id,
        category=payload.category,
        priority=payload.priority,
        callback_url=payload.callback_url,
    )
    return WebhookIngestResponse(
        status=outcome, ticket_id=ticket.id if ticket else None, reason=reason
    )
