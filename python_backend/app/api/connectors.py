import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.core.config import settings
from app.db.session import get_db
from app.models.connector_connection import ConnectorConnection
from app.models.user import User
from app.schemas.connectors import (
    ConnectResponse,
    ConnectRequest,
    ConnectorConnectionListResponse,
    ConnectorConnectionResponse,
    ConnectorInfo,
    ConnectorMessageResponse,
    Provider,
)
from app.services.composio_client import get_composio_client


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/connectors", tags=["Connectors"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


CONNECTORS = {
    "googledrive": {
        "name": "Google Drive",
        "toolkit_slug": "googledrive",
        "setting": "composio_google_drive_auth_config_id",
    },
    "googlesheets": {
        "name": "Google Sheets",
        "toolkit_slug": "googlesheets",
        "setting": "composio_google_sheets_auth_config_id",
    },
    "gmail": {
        "name": "Gmail",
        "toolkit_slug": "gmail",
        "setting": "composio_gmail_auth_config_id",
    },
}


def get_auth_config_id(provider: str) -> str:
    connector = CONNECTORS.get(provider)

    if connector is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector not found",
        )

    auth_config_id = getattr(settings, connector["setting"], "")

    if not auth_config_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Connector is not configured",
        )

    return auth_config_id


def get_owned_connection(
    db: Session,
    user: User,
    connection_id: uuid.UUID,
) -> ConnectorConnection:
    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection_id,
            ConnectorConnection.user_id == user.id,
        )
    )

    if connection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found",
        )

    return connection


def response_from_connection(
    connection: ConnectorConnection,
) -> ConnectorConnectionResponse:
    return ConnectorConnectionResponse(
        id=connection.id,
        provider=connection.provider,
        status=connection.status,
        purpose=connection.purpose,
        display_name=connection.display_name,
        created_at=connection.created_at,
        updated_at=connection.updated_at,
    )


@router.get("", response_model=list[ConnectorInfo])
def list_connectors() -> list[ConnectorInfo]:
    """List supported integrations and whether each is configured."""

    return [
        ConnectorInfo(
            provider=provider,
            name=connector["name"],
            toolkit_slug=connector["toolkit_slug"],
            configured=bool(
                getattr(settings, connector["setting"], "")
            ),
        )
        for provider, connector in CONNECTORS.items()
    ]


@router.post(
    "/{provider}/connect",
    response_model=ConnectResponse,
    dependencies=[Depends(require_csrf)],
)
def connect_provider(
    provider: Provider,
    user: CurrentUser,
    db: DbSession,
    payload: ConnectRequest = ConnectRequest(),
) -> ConnectResponse:
    """Create an OAuth link for the authenticated user."""

    auth_config_id = get_auth_config_id(provider)

    existing = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.provider == provider,
            ConnectorConnection.purpose == payload.purpose,
            ConnectorConnection.display_name == payload.display_name,
        )
    )

    if existing and existing.status in {"pending", "connected"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A connection already exists or is pending",
        )

    composio_user_id = str(user.id)

    try:
        client = get_composio_client()
        connection_request = client.connected_accounts.link(
            user_id=composio_user_id,
            auth_config_id=auth_config_id,
            callback_url=settings.composio_callback_url or None,
            allow_multiple=True,
        )
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Composio is not configured",
        )
    except Exception:
        logger.exception("Composio failed to create a connection link")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to start the connection flow",
        )

    if not connection_request.redirect_url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Composio did not return an authorization URL",
        )

    if existing:
        connection = existing
        connection.auth_config_id = auth_config_id
        connection.purpose = payload.purpose
        connection.display_name = payload.display_name.strip()
        connection.composio_user_id = composio_user_id
        connection.connection_request_id = str(connection_request.id)
        connection.connected_account_id = None
        connection.status = "pending"
    else:
        connection = ConnectorConnection(
            user_id=user.id,
            provider=provider,
            purpose=payload.purpose,
            display_name=payload.display_name.strip(),
            toolkit_slug=CONNECTORS[provider]["toolkit_slug"],
            auth_config_id=auth_config_id,
            composio_user_id=composio_user_id,
            connection_request_id=str(connection_request.id),
            status="pending",
        )
        db.add(connection)

    try:
        db.commit()
        db.refresh(connection)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A connection with this provider, purpose, and name already exists",
        )

    return ConnectResponse(
        connection_id=connection.id,
        redirect_url=connection_request.redirect_url,
        status="pending",
    )


@router.get(
    "/connections",
    response_model=ConnectorConnectionListResponse,
)
def list_connections(
    user: CurrentUser,
    db: DbSession,
) -> ConnectorConnectionListResponse:
    """List only the authenticated user's connections."""

    connections = db.scalars(
        select(ConnectorConnection)
        .where(ConnectorConnection.user_id == user.id)
        .order_by(ConnectorConnection.created_at.desc())
    ).all()

    return ConnectorConnectionListResponse(
        connections=[
            response_from_connection(connection)
            for connection in connections
        ]
    )


@router.get(
    "/connections/{connection_id}/status",
    response_model=ConnectorConnectionResponse,
)
def check_connection_status(
    connection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> ConnectorConnectionResponse:
    """Check OAuth completion for a connection owned by this user."""

    connection = get_owned_connection(db, user, connection_id)

    if connection.status != "pending" or not connection.connection_request_id:
        return response_from_connection(connection)

    try:
        client = get_composio_client()
        result = client.connected_accounts.wait_for_connection(
            connection.connection_request_id,
            timeout=1.0,
        )
    except TimeoutError:
        # OAuth may still be in progress. The frontend can poll again.
        return response_from_connection(connection)
    except Exception:
        logger.exception(
            "Unable to check Composio status for local connection %s",
            connection.id,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to verify connection status",
        )

    raw_status = str(getattr(result, "status", "ACTIVE")).upper()
    account_id = (
        getattr(result, "id", None)
        or getattr(result, "connected_account_id", None)
    )

    if "ACTIVE" in raw_status or "CONNECTED" in raw_status:
        connection.status = "connected"
        connection.connected_account_id = str(
            account_id or connection.connection_request_id
        )
    elif any(value in raw_status for value in ("FAILED", "ERROR", "EXPIRED")):
        connection.status = "failed"

    db.commit()
    db.refresh(connection)

    return response_from_connection(connection)


@router.delete(
    "/connections/{connection_id}",
    response_model=ConnectorMessageResponse,
    dependencies=[Depends(require_csrf)],
)
def disconnect_provider(
    connection_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
) -> ConnectorMessageResponse:
    """Revoke an established connection owned by the current user."""

    connection = get_owned_connection(db, user, connection_id)

    if connection.status == "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Connection is pending. Check its status before disconnecting.",
        )

    if connection.connected_account_id:
        try:
            client = get_composio_client()
            client.connected_accounts.revoke(
                connection.connected_account_id
            )
        except Exception:
            logger.exception(
                "Composio could not revoke connection %s",
                connection.id,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to revoke the external connection",
            )

    connection.status = "disconnected"
    connection.connected_account_id = None
    connection.connection_request_id = None

    db.commit()

    return ConnectorMessageResponse(
        message="Connection disconnected"
    )