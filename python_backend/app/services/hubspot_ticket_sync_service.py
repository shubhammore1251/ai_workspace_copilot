from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.composio_client import get_tools
from app.models.connector_connection import ConnectorConnection
from app.services.composio_client import get_composio_client
from app.services.composio_tool_service import execute_composio_tool_for_connection
from app.services.external_ticket_ingestion import persist_external_ticket

logger = logging.getLogger(__name__)
PAGE_SIZE = 100
MAX_SYNC_LIMIT = 500
TICKET_PROPERTIES = [
    "subject",
    "content",
    "hs_ticket_priority",
    "hs_pipeline_stage",
    "hs_createdate",
    "hs_lastmodifieddate",
]
LIST_ACTIONS = ("HUBSPOT_LIST_TICKETS", "HUBSPOT_SEARCH_TICKETS", "HUBSPOT_GET_TICKETS")


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        dumped = value.model_dump()
        return dumped if isinstance(dumped, dict) else {}
    if hasattr(value, "dict"):
        dumped = value.dict()
        return dumped if isinstance(dumped, dict) else {}
    return {}


def _schema_for_action(
    connection: ConnectorConnection, action_name: str
) -> dict[str, Any] | None:
    client = get_composio_client()
    tools = list(get_tools(client, connection.composio_user_id, tools=[action_name]))
    for tool in tools:
        name = str(
            getattr(tool, "name", None) or getattr(tool, "slug", None) or ""
        ).upper()
        if name != action_name:
            continue
        schema = getattr(tool, "args_schema", None)
        if schema is None:
            continue
        if isinstance(schema, dict):
            return schema
        if hasattr(schema, "model_json_schema"):
            return schema.model_json_schema()
        if hasattr(schema, "schema"):
            return schema.schema()
    return None


def _build_list_arguments(
    schema: dict[str, Any], after: str | None
) -> dict[str, Any] | None:
    properties = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    candidates: dict[str, Any] = {
        "limit": PAGE_SIZE,
        "page_size": PAGE_SIZE,
        "per_page": PAGE_SIZE,
        "properties": TICKET_PROPERTIES,
        "after": after,
        "cursor": after,
        "page_token": after,
        "next_page_token": after,
        "starting_after": after,
        "filter_groups": [],
        "filters": [],
        "sorts": [{"propertyName": "hs_lastmodifieddate", "direction": "DESCENDING"}],
    }
    arguments = {
        key: candidates[key]
        for key in properties
        if key in candidates and candidates[key] is not None
    }
    if after is not None and not any(
        key in arguments
        for key in (
            "after",
            "cursor",
            "page_token",
            "next_page_token",
            "starting_after",
        )
    ):
        return None
    # Do not guess values for unknown required parameters. Try another reviewed
    # list/search action instead, or return a clear configuration error.
    if any(key not in arguments for key in required):
        return None
    return arguments


def _extract_records(payload: Any) -> tuple[list[dict[str, Any]], str | None]:
    current = payload
    for _ in range(4):
        if hasattr(current, "model_dump"):
            current = current.model_dump()
        elif hasattr(current, "dict") and not isinstance(current, dict):
            current = current.dict()
        if isinstance(current, list):
            records = [_as_dict(item) for item in current]
            return [item for item in records if item], None
        if not isinstance(current, dict):
            return [], None
        if current.get("successful") is False or current.get("success") is False:
            detail = (
                current.get("error")
                or current.get("message")
                or "HubSpot action failed."
            )
            raise RuntimeError(str(detail)[:300])
        records = None
        for key in ("results", "tickets", "objects", "items"):
            if isinstance(current.get(key), list):
                records = current[key]
                break
        if records is not None:
            paging = current.get("paging") or {}
            next_page = paging.get("next") if isinstance(paging, dict) else None
            next_cursor = None
            if isinstance(next_page, dict):
                next_cursor = next_page.get("after") or next_page.get("cursor")
            next_cursor = (
                next_cursor or current.get("next_cursor") or current.get("after")
            )
            return [_as_dict(item) for item in records if _as_dict(item)], str(
                next_cursor
            ) if next_cursor else None
        nested = next(
            (
                current.get(key)
                for key in ("data", "response_data", "result", "output")
                if current.get(key) is not None
            ),
            None,
        )
        if nested is None:
            return [], None
        current = nested
    return [], None


def _ticket_properties(record: dict[str, Any]) -> dict[str, Any]:
    properties = record.get("properties")
    return properties if isinstance(properties, dict) else record


def _property_text(properties: dict[str, Any], *names: str) -> str:
    for name in names:
        value = properties.get(name)
        if isinstance(value, dict):
            value = value.get("value")
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _normalize_ticket(record: dict[str, Any]) -> dict[str, str] | None:
    ticket_id = str(record.get("id") or record.get("ticket_id") or "").strip()
    properties = _ticket_properties(record)
    subject = _property_text(properties, "subject", "hs_ticket_subject", "name")
    body = _property_text(properties, "content", "hs_ticket_body", "description")
    if not ticket_id or not subject:
        return None
    if not body:
        body = "No ticket description was provided by HubSpot. Open the original HubSpot ticket for its full context."
    priority_raw = _property_text(properties, "hs_ticket_priority", "priority").lower()
    priority_map = {
        "urgent": "urgent",
        "high": "high",
        "medium": "normal",
        "normal": "normal",
        "low": "normal",
    }
    email = _property_text(properties, "email", "contact_email") or None
    return {
        "id": ticket_id,
        "subject": subject[:300],
        "body": body[:20000],
        "customer_email": email or "",
        "priority": priority_map.get(priority_raw, "normal"),
    }


def sync_hubspot_tickets(
    db: Session,
    user_id: uuid.UUID,
    *,
    connection_id: uuid.UUID | None = None,
    limit: int = 100,
    after: str | None = None,
) -> dict[str, Any]:
    if limit < 1 or limit > MAX_SYNC_LIMIT:
        raise HTTPException(422, f"limit must be between 1 and {MAX_SYNC_LIMIT}")

    query = select(ConnectorConnection).where(
        ConnectorConnection.user_id == user_id,
        ConnectorConnection.provider == "hubspot",
        ConnectorConnection.status == "connected",
        ConnectorConnection.connected_account_id.is_not(None),
    )
    if connection_id:
        query = query.where(ConnectorConnection.id == connection_id)
    connections = db.scalars(query.order_by(ConnectorConnection.created_at.asc())).all()
    if not connections:
        raise HTTPException(409, "Connect a HubSpot account before syncing tickets.")
    if len(connections) > 1 and connection_id is None:
        raise HTTPException(
            409, "Multiple HubSpot connections exist. Select a connection to sync."
        )
    connection = connections[0]

    selected_action = None
    first_schema = None
    for action_name in LIST_ACTIONS:
        try:
            schema = _schema_for_action(connection, action_name)
        except Exception:
            logger.info(
                "HubSpot list action unavailable: %s", action_name, exc_info=True
            )
            continue
        if schema and _build_list_arguments(schema, None) is not None:
            selected_action, first_schema = action_name, schema
            break
    if not selected_action or not first_schema:
        raise HTTPException(
            502,
            "No compatible HubSpot ticket-list action is available. Verify the enabled Composio ticket action schemas.",
        )

    imported = skipped = failed = fetched = 0
    errors: list[dict[str, str]] = []
    cursor: str | None = after
    seen_cursors: set[str] = {after} if after else set()
    has_more = False

    while fetched < limit:
        schema = (
            first_schema
            if cursor is None
            else _schema_for_action(connection, selected_action)
        )
        arguments = _build_list_arguments(schema or {}, cursor)
        if arguments is None:
            if cursor is not None:
                raise HTTPException(
                    502,
                    "The selected HubSpot ticket action does not support cursor pagination.",
                )
            break
        arguments = dict(arguments)
        for key in ("limit", "page_size", "per_page"):
            if key in arguments:
                arguments[key] = min(PAGE_SIZE, limit - fetched)
        try:
            response = execute_composio_tool_for_connection(
                db,
                connection,
                selected_action,
                arguments,
                expected_access="read",
            )
        except Exception as exc:
            logger.exception("HubSpot ticket listing failed")
            if fetched == 0:
                raise HTTPException(
                    502, f"HubSpot ticket fetch failed: {str(exc)[:300]}"
                ) from exc
            errors.append({"stage": "fetch", "message": str(exc)[:300]})
            failed += 1
            break

        records, next_cursor = _extract_records(response)
        if not records:
            break
        records = records[: max(0, limit - fetched)]
        fetched += len(records)
        for raw_record in records:
            normalized = _normalize_ticket(raw_record)
            if normalized is None:
                skipped += 1
                continue
            try:
                outcome, _, reason = persist_external_ticket(
                    db,
                    user_id=user_id,
                    source="hubspot",
                    external_id=normalized["id"],
                    external_ticket_id=normalized["id"],
                    customer_email=normalized["customer_email"] or None,
                    subject=normalized["subject"],
                    body=normalized["body"],
                    priority=normalized["priority"],
                )
                if outcome == "created":
                    imported += 1
                else:
                    skipped += 1
            except Exception as exc:
                db.rollback()
                failed += 1
                errors.append(
                    {"ticket_id": normalized["id"], "message": str(exc)[:300]}
                )
                logger.exception(
                    "Failed to import HubSpot ticket id=%s", normalized["id"]
                )
        if not next_cursor or next_cursor in seen_cursors:
            break
        if fetched >= limit:
            cursor = next_cursor
            has_more = True
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor

    return {
        "provider": "hubspot",
        "connection_id": str(connection.id),
        "action": selected_action,
        "fetched": fetched,
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
        "has_more": has_more,
        "next_cursor": cursor if has_more else None,
        "errors": errors[:20],
    }
