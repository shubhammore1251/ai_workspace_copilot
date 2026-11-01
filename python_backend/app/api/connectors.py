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
from app.models.support_mailbox import SupportMailbox
from app.models.user import User
from app.schemas.connectors import (
    ConnectResponse,
    ConnectRequest,
    ConnectorConnectionListResponse,
    ConnectorConnectionResponse,
    ConnectorInfo,
    ConnectorMessageResponse,
    Provider,
    SupportMailboxCreate,
    SupportMailboxUpdate,
    SupportMailboxResponse,
)
from app.services.composio_client import get_composio_client


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/connectors", tags=["Connectors"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "/support-mailboxes",
    response_model=SupportMailboxResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_support_mailbox(
    payload: SupportMailboxCreate, user: CurrentUser, db: DbSession
):
    email = payload.support_email.strip().lower()
    keywords = list(
        dict.fromkeys(item.strip() for item in payload.subject_keywords if item.strip())
    )
    if any(len(item) > 80 for item in keywords):
        raise HTTPException(422, "Subject keywords must be 80 characters or fewer")
    mailbox = SupportMailbox(
        user_id=user.id,
        support_email=email,
        subject_keywords=keywords,
        batch_size=payload.batch_size,
    )
    db.add(mailbox)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This support email is already configured")
    db.refresh(mailbox)
    return mailbox


@router.get("/support-mailboxes", response_model=list[SupportMailboxResponse])
def list_support_mailboxes(user: CurrentUser, db: DbSession):
    return db.scalars(
        select(SupportMailbox)
        .where(SupportMailbox.user_id == user.id)
        .order_by(SupportMailbox.created_at.desc())
    ).all()


@router.patch(
    "/support-mailboxes/{mailbox_id}",
    response_model=SupportMailboxResponse,
    dependencies=[Depends(require_csrf)],
)
def update_support_mailbox(
    mailbox_id: uuid.UUID,
    payload: SupportMailboxUpdate,
    user: CurrentUser,
    db: DbSession,
):
    mailbox = db.scalar(
        select(SupportMailbox).where(
            SupportMailbox.id == mailbox_id, SupportMailbox.user_id == user.id
        )
    )
    if mailbox is None:
        raise HTTPException(404, "Support mailbox not found")
    values = payload.model_dump(exclude_unset=True)
    if "support_email" in values and values["support_email"] is not None:
        values["support_email"] = values["support_email"].strip().lower()
    if "subject_keywords" in values and values["subject_keywords"] is not None:
        values["subject_keywords"] = list(
            dict.fromkeys(
                item.strip() for item in values["subject_keywords"] if item.strip()
            )
        )
        if any(len(item) > 80 for item in values["subject_keywords"]):
            raise HTTPException(422, "Subject keywords must be 80 characters or fewer")
    for key, value in values.items():
        setattr(mailbox, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This support email is already configured")
    db.refresh(mailbox)
    return mailbox


@router.delete(
    "/support-mailboxes/{mailbox_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_support_mailbox(mailbox_id: uuid.UUID, user: CurrentUser, db: DbSession):
    mailbox = db.scalar(
        select(SupportMailbox).where(
            SupportMailbox.id == mailbox_id, SupportMailbox.user_id == user.id
        )
    )
    if mailbox is None:
        raise HTTPException(404, "Support mailbox not found")
    if db.scalar(
        select(ConnectorConnection.id).where(
            ConnectorConnection.support_mailbox_id == mailbox.id,
            ConnectorConnection.status.in_(["pending", "connected"]),
        )
    ):
        raise HTTPException(
            409,
            "Disconnect the linked email account before deleting this configuration",
        )
    db.delete(mailbox)
    db.commit()
    return None


CONNECTORS = {
    "gmail": {
        "name": "Gmail",
        "logo_url": "logos:google-gmail",
        "toolkit_slug": "gmail",
        "setting": "composio_gmail_auth_config_id",
    },
    "googlesheets": {
        "name": "Google Sheets",
        "logo_url": "thesvg-color:google-sheets-2026",
        "toolkit_slug": "googlesheets",
        "setting": "composio_google_sheets_auth_config_id",
    },
    "googledrive": {
        "name": "Google Drive",
        "logo_url": "logos:google-drive",
        "toolkit_slug": "googledrive",
        "setting": "composio_google_drive_auth_config_id",
    },
    "trello": {
        "name": "Trello",
        "logo_url": "devicon:trello",
        "toolkit_slug": "trello",
        "setting": "composio_trello_auth_config_id",
    },
    "microsoft_teams": {
        "name": "Microsoft Teams",
        "logo_url": "selfhst:microsoft-teams",
        "toolkit_slug": "microsoft_teams",
        "setting": "composio_microsoft_teams_auth_config_id",
    },
    "jira": {
        "name": "Jira",
        "logo_url": "logos:jira",
        "toolkit_slug": "jira",
        "setting": "composio_jira_auth_config_id",
    },
    "googlecalendar": {
        "name": "Google Calendar",
        "logo_url": "logos:google-calendar",
        "toolkit_slug": "googlecalendar",
        "setting": "composio_google_calendar_auth_config_id",
    },
    "slack": {
        "name": "Slack",
        "logo_url": "devicon:slack",
        "toolkit_slug": "slack",
        "setting": "composio_slack_auth_config_id",
    },
    "outlook": {
        "name": "Outlook",
        "logo_url": "thesvg-color:microsoft-outlook",
        "toolkit_slug": "outlook",
        "setting": "composio_outlook_auth_config_id",
    },
    "notion": {
        "name": "Notion",
        "logo_url": "devicon:notion",
        "toolkit_slug": "notion",
        "setting": "composio_notion_auth_config_id",
    },
    "hubspot": {
        "name": "HubSpot",
        "logo_url": "thesvg-color:hubspot",
        "toolkit_slug": "hubspot",
        "setting": "composio_hubspot_auth_config_id",
    },
    "zendesk": {
        "name": "Zendesk",
        "logo_url": "thesvg-color:zendesk",
        "toolkit_slug": "zendesk",
        "setting": "composio_zendesk_auth_config_id",
    },
}

ACTIVE_COMPOSIO_STATUSES = {"ACTIVE"}
FAILED_COMPOSIO_STATUSES = {"FAILED", "EXPIRED", "INACTIVE", "REVOKED"}
PENDING_COMPOSIO_STATUSES = {"INITIALIZING", "INITIATED"}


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
        support_mailbox_id=connection.support_mailbox_id,
        created_at=connection.created_at,
        updated_at=connection.updated_at,
    )


def _normalize_status(value: object) -> str:
    return str(value or "").strip().upper()


def _sync_connected_account_status(
    db: Session,
    connection: ConnectorConnection,
    client: object,
) -> None:
    """Synchronize a persisted connection with its exact Composio account."""
    if not connection.connected_account_id:
        # Never use a connection request ID as a connected account ID.
        if connection.status == "connected":
            connection.status = "failed"
            db.commit()
        return

    account = client.connected_accounts.get(str(connection.connected_account_id))

    print(f"account: {account}")

    raw_status = _normalize_status(getattr(account, "status", None))

    print(f"raw_status: {raw_status}")

    if raw_status in ACTIVE_COMPOSIO_STATUSES:
        connection.status = "connected"
    elif raw_status in FAILED_COMPOSIO_STATUSES:
        connection.status = "failed"
    elif raw_status in PENDING_COMPOSIO_STATUSES:
        connection.status = "pending"
    else:
        # Unknown statuses must not be interpreted as active.
        raise RuntimeError(
            f"Composio returned an unrecognized connected-account status: "
            f"{raw_status or 'missing'}"
        )

    db.commit()
    db.refresh(connection)


@router.get("", response_model=list[ConnectorInfo])
def list_connectors() -> list[ConnectorInfo]:
    """List supported integrations and whether each is configured."""
    return [
        ConnectorInfo(
            provider=provider,
            name=connector["name"],
            logo_url=connector["logo_url"],
            toolkit_slug=connector["toolkit_slug"],
            configured=bool(getattr(settings, connector["setting"], "")),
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

    mailbox = None
    if payload.purpose == "support_inbound":
        if provider != "gmail":
            raise HTTPException(422, "Support inbox polling currently supports Gmail")
        if payload.support_mailbox_id is None:
            raise HTTPException(
                422,
                "Create a support mailbox configuration before connecting the email account",
            )
        mailbox = db.scalar(
            select(SupportMailbox).where(
                SupportMailbox.id == payload.support_mailbox_id,
                SupportMailbox.user_id == user.id,
                SupportMailbox.is_enabled.is_(True),
            )
        )
        if mailbox is None:
            raise HTTPException(404, "Enabled support mailbox configuration not found")
    elif payload.support_mailbox_id is not None:
        raise HTTPException(
            422, "support_mailbox_id is only valid for support_inbound connections"
        )

    display_name = (mailbox.support_email if mailbox else payload.display_name).strip()
    existing = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.provider == provider,
            ConnectorConnection.purpose == payload.purpose,
            ConnectorConnection.display_name == display_name,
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
        connection.display_name = display_name
        connection.composio_user_id = composio_user_id
        connection.connection_request_id = str(connection_request.id)
        connection.connected_account_id = None
        connection.status = "pending"
        connection.support_mailbox_id = mailbox.id if mailbox else None
    else:
        connection = ConnectorConnection(
            user_id=user.id,
            provider=provider,
            purpose=payload.purpose,
            display_name=display_name,
            toolkit_slug=CONNECTORS[provider]["toolkit_slug"],
            auth_config_id=auth_config_id,
            composio_user_id=composio_user_id,
            connection_request_id=str(connection_request.id),
            status="pending",
            support_mailbox_id=mailbox.id if mailbox else None,
        )
        db.add(connection)

    try:
        db.commit()
        db.refresh(connection)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A connection with this provider, purpose, and name already exists"
            ),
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
        connections=[response_from_connection(connection) for connection in connections]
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
    """Check the current Composio status for a user's connection."""
    connection = get_owned_connection(db, user, connection_id)

    try:
        client = get_composio_client()

        if connection.status == "pending":
            if not connection.connection_request_id:
                return response_from_connection(connection)

            try:
                result = client.connected_accounts.wait_for_connection(
                    connection.connection_request_id,
                    timeout=1.0,
                )
            except TimeoutError:
                # OAuth is not complete yet. Leave the status unchanged.
                return response_from_connection(connection)

            account_id = getattr(result, "id", None) or getattr(
                result, "connected_account_id", None
            )

            if not account_id:
                logger.error(
                    "Composio returned no connected account ID for local connection %s",
                    connection.id,
                )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Composio did not return a connected account ID",
                )

            connection.connected_account_id = str(account_id)

        if connection.connected_account_id:
            _sync_connected_account_status(db, connection, client)
        elif connection.status == "connected":
            connection.status = "failed"
            db.commit()
            db.refresh(connection)

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "Unable to verify Composio status for local connection %s",
            connection.id,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to verify connection status",
        )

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
            client.connected_accounts.revoke(str(connection.connected_account_id))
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

    return ConnectorMessageResponse(message="Connection disconnected")
