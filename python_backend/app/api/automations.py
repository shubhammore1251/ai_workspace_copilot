import logging
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_workspace_user, require_csrf
from app.db.session import get_db
from app.models.automation_rule import AutomationExecution, AutomationRule
from app.models.connector_connection import ConnectorConnection
from app.models.integration_catalog import IntegrationCatalog, IntegrationActionCatalog
from app.models.support_ticket import SupportTicket
from app.models.ticket_workflow_run import TicketWorkflowRun
from app.models.user import User
from app.services.automation_service import SUPPORTED_EVENTS, validate_conditions
from app.services.automation_validation import validate_automation_arguments
from app.tools.registry import classify_tool_name, provider_for_tool_name
from app.services.composio_client import get_composio_client
from app.core.cache import get_json, set_json
from app.tools.registry import (
    AUTOMATION_ACTION_ALLOWLIST,
    ACTION_CATALOG,
    catalog_action,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/automations", tags=["Automations"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_workspace_user)]


def _provider_result_failed(result: Any) -> bool:
    if not isinstance(result, dict):
        return False
    if result.get("successful") is False or result.get("success") is False:
        return True
    nested = result.get("data")
    return isinstance(nested, dict) and (
        nested.get("successful") is False or nested.get("success") is False
    )


def _normalize_automation_rule_name(value: str) -> str:
    """Normalize a rule name and reject HTML markup at the API boundary."""
    normalized = value.strip()
    if not 2 <= len(normalized) <= 120:
        raise ValueError("Rule name must contain between 2 and 120 characters")
    if "<" in normalized or ">" in normalized:
        raise ValueError("Rule name must not contain HTML markup")
    return normalized


class AutomationRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    trigger_event: str
    connection_id: uuid.UUID
    provider: str = Field(min_length=2, max_length=50)
    tool_name: str = Field(min_length=3, max_length=160)
    arguments_template: dict[str, Any]
    conditions: dict[str, Any] = Field(
        default_factory=lambda: {"logic": "all", "rules": []}
    )
    execution_mode: str = Field(default="approval", pattern="^(approval|auto)$")
    is_enabled: bool = True

    @field_validator("name")
    @classmethod
    def normalize_rule_name(cls, value: str) -> str:
        return _normalize_automation_rule_name(value)

    @field_validator("conditions")
    @classmethod
    def validate_rule_conditions(cls, value: dict[str, Any]) -> dict[str, Any]:
        return validate_conditions(value)


class AutomationRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    arguments_template: dict[str, Any] | None = None
    conditions: dict[str, Any] | None = None
    execution_mode: str | None = Field(default=None, pattern="^(approval|auto)$")
    is_enabled: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_rule_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_automation_rule_name(value)

    @field_validator("conditions")
    @classmethod
    def validate_rule_conditions(
        cls, value: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        return validate_conditions(value) if value is not None else None


def _rule_payload(rule: AutomationRule) -> dict:
    return {
        "id": str(rule.id),
        "name": rule.name,
        "description": rule.description,
        "trigger_event": rule.trigger_event,
        "connection_id": str(rule.connection_id),
        "provider": rule.provider,
        "tool_name": rule.tool_name,
        "arguments_template": rule.arguments_template,
        "conditions": rule.conditions or {"logic": "all", "rules": []},
        "execution_mode": rule.execution_mode or "approval",
        "is_enabled": rule.is_enabled,
        "created_at": rule.created_at,
        "updated_at": rule.updated_at,
    }


def _composio_tool_value(tool: Any, key: str) -> Any:
    """Read metadata from either SDK model objects or dictionary responses."""
    if isinstance(tool, dict):
        return tool.get(key)
    return getattr(tool, key, None)


def _composio_input_schema(tool: Any) -> dict[str, Any] | None:
    """Convert the schema exposed by Composio/LangChain into JSON Schema."""
    args_schema = _composio_tool_value(tool, "args_schema")
    if args_schema is not None:
        for method_name in ("model_json_schema", "schema"):
            method = getattr(args_schema, method_name, None)
            if callable(method):
                try:
                    schema = method()
                except Exception:
                    logger.exception("Unable to serialize Composio args_schema")
                    continue
                if isinstance(schema, dict):
                    return schema

    # Older Composio SDK objects may expose the raw input schema instead.
    for key in ("input_parameters", "input_schema", "parameters"):
        schema = _composio_tool_value(tool, key)
        if hasattr(schema, "model_dump"):
            schema = schema.model_dump()
        elif hasattr(schema, "dict"):
            schema = schema.dict()
        if isinstance(schema, dict):
            return schema
    return None


def _validate_rule_action_arguments(
    connection, tool_name: str, arguments: dict[str, Any]
) -> None:
    """Validate friendly HubSpot rule configuration against the real Composio schema."""
    normalized_name = str(tool_name or "").strip().upper()
    if normalized_name in {
        "HUBSPOT_CREATE_TICKET",
        "HUBSPOT_UPDATE_TICKET",
        "HUBSPOT_CREATE_NOTE",
    }:
        from app.services.hubspot_automation_service import (
            hubspot_rule_validation_arguments,
        )

        provider_arguments = hubspot_rule_validation_arguments(
            normalized_name, arguments
        )
        validate_automation_arguments(connection, normalized_name, provider_arguments)
        return
    validate_automation_arguments(connection, normalized_name, arguments)


@router.get("/hubspot/tickets")
def list_connected_hubspot_tickets(
    connection_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(100, ge=1, le=100),
):
    """Read HubSpot tickets for automation selectors without importing them locally."""
    from app.services.composio_tool_service import execute_composio_tool_for_connection
    from app.services.hubspot_ticket_sync_service import (
        LIST_ACTIONS,
        _build_list_arguments,
        _extract_records,
        _normalize_ticket,
        _schema_for_action,
    )

    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection_id,
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.provider == "hubspot",
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
            ConnectorConnection.purpose == "general",
        )
    )
    if connection is None:
        raise HTTPException(404, "Connected HubSpot account not found.")

    selected_action = None
    selected_schema = None
    for action_name in LIST_ACTIONS:
        try:
            schema = _schema_for_action(connection, action_name)
        except Exception:
            logger.info(
                "HubSpot ticket selector action unavailable: %s",
                action_name,
                exc_info=True,
            )
            continue
        if schema and _build_list_arguments(schema, None) is not None:
            selected_action, selected_schema = action_name, schema
            break
    if not selected_action or not selected_schema:
        raise HTTPException(
            502, "No compatible HubSpot ticket-list action is available."
        )

    arguments = _build_list_arguments(selected_schema, None)
    if arguments is None:
        raise HTTPException(502, "HubSpot ticket-list arguments could not be prepared.")
    for key in ("limit", "page_size", "per_page"):
        if key in arguments:
            arguments[key] = min(limit, 100)

    try:
        response = execute_composio_tool_for_connection(
            db,
            connection,
            selected_action,
            arguments,
            expected_access="read",
        )
        records, _next_cursor = _extract_records(response)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Read-only HubSpot ticket selector failed.")
        raise HTTPException(
            502, "Unable to load tickets from the connected HubSpot account."
        ) from exc

    tickets = []
    for record in records:
        normalized = _normalize_ticket(record)
        if normalized is None:
            continue
        properties = (
            record.get("properties")
            if isinstance(record.get("properties"), dict)
            else record
        )
        tickets.append(
            {
                "id": normalized["id"],
                "subject": normalized["subject"],
                "description": normalized["body"],
                "priority": normalized["priority"],
                "stage": str(properties.get("hs_pipeline_stage") or ""),
                "pipeline": str(properties.get("hs_pipeline") or "0"),
            }
        )
    return {"items": tickets, "total": len(tickets)}


@router.get("/ticket-actions")
def list_ticket_assistant_actions(
    connection_id: uuid.UUID, db: DbSession, user: CurrentUser
):
    """Discover actions enabled for Ticket Chat, independently of automation policy."""
    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection_id,
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
            ConnectorConnection.purpose == "general",
        )
    )
    if connection is None:
        raise HTTPException(404, "Connected general-purpose integration not found")

    integration = db.get(IntegrationCatalog, connection.provider)
    if (
        integration is None
        or integration.status != "active"
        or not integration.is_enabled
        or not integration.is_implemented
    ):
        raise HTTPException(404, "Integration is unavailable")
    if not connection.composio_user_id:
        raise HTTPException(
            409, "The integration is missing its Composio user identifier"
        )

    enabled_rows = db.scalars(
        select(IntegrationActionCatalog).where(
            IntegrationActionCatalog.provider == connection.provider,
            IntegrationActionCatalog.is_enabled.is_(True),
        )
    ).all()
    eligible = {
        row.action_name: row
        for row in enabled_rows
        if (catalog_action(row.action_name, connection.provider) or {}).get(
            "ticket_assistant"
        )
        is True
        and classify_tool_name(row.action_name, connection.provider)
        in {"read", "write"}
    }
    if not eligible:
        return {"provider": connection.provider, "actions": []}

    cache_key = (
        f"awc:ticket-actions:{connection.id}:{connection.connected_account_id}:"
        f"{connection.toolkit_slug or connection.provider}"
    )
    cached = get_json(cache_key)
    if cached is not None:
        cached = [item for item in cached if item.get("name") in eligible]
        return {"provider": connection.provider, "actions": cached}

    try:
        discovered = get_composio_client().tools.get(
            connection.composio_user_id, tools=sorted(eligible)
        )
        actions = []
        for tool in discovered or []:
            name = _composio_tool_value(tool, "name") or _composio_tool_value(
                tool, "slug"
            )
            name = str(name or "").strip().upper()
            row = eligible.get(name)
            catalog_entry = catalog_action(name, connection.provider) if name else None
            if row is None or catalog_entry is None:
                continue
            actions.append(
                {
                    "name": name,
                    "label": row.label,
                    "description": row.description,
                    "access": row.access,
                    "requires_approval": row.requires_approval,
                    "user_action_id": str(catalog_entry["user_action_id"]),
                    "ticket_assistant": True,
                    "input_schema": _composio_input_schema(tool),
                }
            )
        actions.sort(key=lambda item: item["name"])
        set_json(cache_key, actions, ttl_seconds=900)
        return {"provider": connection.provider, "actions": actions}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(
            "Ticket action discovery failed for connection_id=%s", connection.id
        )
        raise HTTPException(502, "Unable to discover Ticket Chat actions") from exc


@router.get("/actions")
def list_automation_actions(connection_id: uuid.UUID, db: DbSession, user: CurrentUser):
    """List supported non-destructive read/write actions for one connected account."""
    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection_id,
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
            ConnectorConnection.purpose == "general",
        )
    )
    if connection is None:
        raise HTTPException(404, "Connected general-purpose integration not found")

    integration = db.get(IntegrationCatalog, connection.provider)
    if (
        integration is None
        or integration.status != "active"
        or not integration.is_enabled
        or not integration.is_implemented
    ):
        raise HTTPException(404, "Integration is unavailable")

    if not connection.composio_user_id:
        raise HTTPException(
            409, "The integration is missing its Composio user identifier"
        )

    toolkit_slug = (connection.toolkit_slug or connection.provider).strip().lower()
    if not toolkit_slug:
        raise HTTPException(
            409, "The integration is missing its Composio toolkit identifier"
        )

    try:
        # The DB connection row above is checked on every request. Cache only
        # stable action metadata by exact Composio account; never cache status.
        cache_key = f"awc:composio-actions:{connection.id}:{connection.connected_account_id}:{toolkit_slug}"
        cached_actions = get_json(cache_key)
        if cached_actions is not None:
            logger.info(
                "Integration action metadata served source=redis provider=%s",
                connection.provider,
            )
            enabled_names = {
                row.action_name
                for row in db.scalars(
                    select(IntegrationActionCatalog).where(
                        IntegrationActionCatalog.provider == connection.provider,
                        IntegrationActionCatalog.is_enabled.is_(True),
                    )
                ).all()
            }
            return {
                "provider": connection.provider,
                "actions": [
                    {
                        **item,
                        "user_action_id": ACTION_CATALOG[item["name"]][
                            "user_action_id"
                        ],
                        "ticket_assistant": bool(
                            ACTION_CATALOG[item["name"]]["ticket_assistant"]
                        ),
                    }
                    for item in cached_actions
                    if item.get("name") in enabled_names
                    and item.get("name") in ACTION_CATALOG
                    and item.get("name")
                    in AUTOMATION_ACTION_ALLOWLIST.get(connection.provider, frozenset())
                ],
            }

        logger.info(
            "Integration action metadata loading source=composio reason=cache_miss provider=%s",
            connection.provider,
        )
        enabled_action_names = sorted(
            row.action_name
            for row in db.scalars(
                select(IntegrationActionCatalog).where(
                    IntegrationActionCatalog.provider == connection.provider,
                    IntegrationActionCatalog.is_enabled.is_(True),
                )
            ).all()
            if row.action_name
            in AUTOMATION_ACTION_ALLOWLIST.get(connection.provider, frozenset())
            and catalog_action(row.action_name, connection.provider) is not None
            and classify_tool_name(row.action_name, connection.provider)
            in {"read", "write"}
        )
        # Discover only reviewed action slugs. HubSpot has hundreds of toolkit
        # actions, so toolkit-wide discovery with a fixed 100-item limit can
        # silently omit ticket operations from the automation builder.
        discovered_tools = (
            get_composio_client().tools.get(
                connection.composio_user_id,
                tools=enabled_action_names,
            )
            if enabled_action_names
            else []
        )

        action_map: dict[str, dict[str, Any]] = {}
        for tool in discovered_tools or []:
            name = _composio_tool_value(tool, "name") or _composio_tool_value(
                tool, "slug"
            )
            if not name:
                continue
            name = str(name).strip().upper()
            catalog_entry = catalog_action(name, connection.provider)
            db_action = db.get(IntegrationActionCatalog, name)
            if (
                catalog_entry is None
                or db_action is None
                or not db_action.is_enabled
                or name
                not in AUTOMATION_ACTION_ALLOWLIST.get(connection.provider, frozenset())
            ):
                continue
            if classify_tool_name(name, connection.provider) not in {"read", "write"}:
                continue
            action_map[name] = {
                "name": name,
                "label": db_action.label,
                "description": db_action.description,
                "access": db_action.access,
                "requires_approval": db_action.requires_approval,
                "user_action_id": str(catalog_entry["user_action_id"]),
                "ticket_assistant": bool(catalog_entry["ticket_assistant"]),
                "input_schema": _composio_input_schema(tool),
            }

        actions = [action_map[name] for name in sorted(action_map)]
        set_json(cache_key, actions, ttl_seconds=900)
        logger.info(
            "Automation action discovery completed: connection_id=%s provider=%s toolkit=%s count=%d",
            connection.id,
            connection.provider,
            toolkit_slug,
            len(actions),
        )
        return {"provider": connection.provider, "actions": actions}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(
            "Automation action discovery failed: connection_id=%s provider=%s toolkit=%s",
            connection.id,
            connection.provider,
            toolkit_slug,
        )
        # Keep credentials and provider response bodies out of the API response;
        # the full traceback is available in backend logs for diagnosis.
        raise HTTPException(
            status_code=502,
            detail=f"Composio action discovery failed ({type(exc).__name__}). Check backend logs.",
        ) from exc


@router.get("/channels")
def list_automation_channels(
    connection_id: uuid.UUID, db: DbSession, user: CurrentUser
):
    """Discover selectable channels for supported messaging integrations."""
    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == connection_id,
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
            ConnectorConnection.purpose == "general",
        )
    )
    if connection is None:
        raise HTTPException(404, "Connected general-purpose integration not found")

    # Resource discovery is isolated behind provider adapters. Add adapters here
    # without adding provider-specific state or logic to the frontend.
    resource_tools = {"slack": "SLACK_LIST_CONVERSATIONS"}
    tool_name = resource_tools.get(connection.provider.lower())
    if not tool_name:
        return {"provider": connection.provider, "channels": []}
    try:
        result = get_composio_client().tools.execute(
            tool_name,
            arguments={
                "types": "public_channel,private_channel",
                "exclude_archived": True,
            },
            user_id=connection.composio_user_id,
            connected_account_id=str(connection.connected_account_id),
            dangerously_skip_version_check=True,
        )
        payload = getattr(result, "data", None) or result
        if isinstance(payload, dict):
            rows = payload.get("channels") or payload.get("data", {}).get(
                "channels", []
            )
        else:
            rows = []
        channels = [
            {
                "id": str(item.get("id") or item.get("channel_id")),
                "name": str(item.get("name") or ""),
            }
            for item in rows
            if isinstance(item, dict)
            and (item.get("id") or item.get("channel_id"))
            and item.get("name")
        ]
        return {"provider": connection.provider, "channels": channels}
    except Exception as exc:
        raise HTTPException(
            502, "Unable to discover channels for this integration"
        ) from exc


@router.get("/rules")
def list_rules(db: DbSession, user: CurrentUser):
    rules = db.scalars(
        select(AutomationRule)
        .where(AutomationRule.user_id == user.id)
        .order_by(AutomationRule.created_at.desc())
    ).all()
    return {
        "items": [_rule_payload(rule) for rule in rules],
        "supported_events": sorted(SUPPORTED_EVENTS),
    }


@router.post("/rules", dependencies=[Depends(require_csrf)])
def create_rule(payload: AutomationRuleCreate, db: DbSession, user: CurrentUser):
    from app.services.usage_limits import effective_limits
    from sqlalchemy import func

    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    limits, unlimited = effective_limits(db, user.id)
    existing_rules = int(
        db.scalar(
            select(func.count(AutomationRule.id)).where(
                AutomationRule.user_id == user.id
            )
        )
        or 0
    )
    if not unlimited and existing_rules >= limits["automation_rules"]:
        raise HTTPException(
            429,
            detail={
                "code": "USAGE_LIMIT_REACHED",
                "metric": "automation_rules",
                "message": "Automation rule limit reached.",
                "used": existing_rules,
                "limit": limits["automation_rules"],
                "remaining": 0,
                "timezone": "UTC",
            },
        )
    if payload.trigger_event not in SUPPORTED_EVENTS:
        raise HTTPException(422, "Unsupported automation trigger")
    try:
        payload.conditions = validate_conditions(payload.conditions)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    integration = db.get(IntegrationCatalog, payload.provider)
    db_action = db.get(IntegrationActionCatalog, payload.tool_name.strip().upper())
    if (
        integration is None
        or integration.status != "active"
        or not integration.is_enabled
        or not integration.is_implemented
        or db_action is None
        or not db_action.is_enabled
        or provider_for_tool_name(payload.tool_name) != payload.provider
        or classify_tool_name(payload.tool_name, payload.provider) != "write"
        or catalog_action(payload.tool_name, payload.provider) is None
        or payload.tool_name.strip().upper()
        not in AUTOMATION_ACTION_ALLOWLIST.get(payload.provider, frozenset())
    ):
        raise HTTPException(
            422,
            "Automation actions must be recognized, non-destructive write actions for the selected provider",
        )
    connection = db.scalar(
        select(ConnectorConnection).where(
            ConnectorConnection.id == payload.connection_id,
            ConnectorConnection.user_id == user.id,
            ConnectorConnection.provider == payload.provider,
            ConnectorConnection.status == "connected",
            ConnectorConnection.connected_account_id.is_not(None),
            ConnectorConnection.purpose == "general",
        )
    )
    if connection is None:
        raise HTTPException(
            409, "Select an active general-purpose connection owned by this workspace"
        )
    try:
        _validate_rule_action_arguments(
            connection, payload.tool_name, payload.arguments_template
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        logger.exception("Automation action schema validation failed")
        raise HTTPException(
            503, "Could not verify the selected action input schema. Please retry."
        ) from exc
    rule = AutomationRule(user_id=user.id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_payload(rule)


@router.patch("/rules/{rule_id}", dependencies=[Depends(require_csrf)])
def update_rule(
    rule_id: uuid.UUID, payload: AutomationRuleUpdate, db: DbSession, user: CurrentUser
):
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == rule_id, AutomationRule.user_id == user.id
        )
    )
    if rule is None:
        raise HTTPException(404, "Automation rule not found")
    changes = payload.model_dump(exclude_unset=True)
    if "conditions" in changes:
        try:
            changes["conditions"] = validate_conditions(changes["conditions"])
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    if "arguments_template" in changes:
        connection = db.scalar(
            select(ConnectorConnection).where(
                ConnectorConnection.id == rule.connection_id,
                ConnectorConnection.user_id == user.id,
                ConnectorConnection.provider == rule.provider,
                ConnectorConnection.status == "connected",
                ConnectorConnection.connected_account_id.is_not(None),
                ConnectorConnection.purpose == "general",
            )
        )
        if connection is None:
            raise HTTPException(
                409, "The automation's connected account is no longer available."
            )
        try:
            _validate_rule_action_arguments(
                connection, rule.tool_name, changes["arguments_template"]
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            logger.exception("Automation action schema validation failed")
            raise HTTPException(
                503, "Could not verify the selected action input schema. Please retry."
            ) from exc
    for key, value in changes.items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    return _rule_payload(rule)


@router.delete(
    "/rules/{rule_id}", status_code=204, dependencies=[Depends(require_csrf)]
)
def delete_rule(rule_id: uuid.UUID, db: DbSession, user: CurrentUser):
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == rule_id, AutomationRule.user_id == user.id
        )
    )
    if rule is None:
        raise HTTPException(404, "Automation rule not found")
    db.delete(rule)
    db.commit()


@router.get("/executions")
def list_executions(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    rows = db.execute(
        select(AutomationExecution, AutomationRule, SupportTicket)
        .join(AutomationRule, AutomationRule.id == AutomationExecution.rule_id)
        .join(SupportTicket, SupportTicket.id == AutomationExecution.ticket_id)
        .where(
            AutomationExecution.user_id == user.id,
            AutomationRule.user_id == user.id,
            SupportTicket.user_id == user.id,
        )
        .order_by(AutomationExecution.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    total = (
        db.scalar(
            select(func.count())
            .select_from(AutomationExecution)
            .where(AutomationExecution.user_id == user.id)
        )
        or 0
    )
    return {
        "items": [
            {
                "id": str(ex.id),
                "rule_id": str(rule.id),
                "rule_name": rule.name,
                "ticket_id": str(ticket.id),
                "ticket_subject": ticket.subject,
                "trigger_event": ex.trigger_event,
                "pending_action_id": str(ex.pending_action_id)
                if ex.pending_action_id
                else None,
                "status": (
                    "failed"
                    if ex.status == "succeeded" and _provider_result_failed(ex.result)
                    else ex.status
                ),
                "execution_mode": rule.execution_mode,
                "decision": (
                    ex.result.get("decision")
                    if isinstance(ex.result, dict) and ex.result.get("decision")
                    else "denied"
                    if ex.status == "denied"
                    else "automatic"
                    if rule.execution_mode == "auto"
                    else "approved"
                    if ex.status in {"approved", "running", "succeeded", "failed"}
                    and rule.execution_mode == "approval"
                    else "pending"
                    if ex.status == "pending_approval"
                    else None
                ),
                "action_type": ex.action_type,
                "action_input": ex.action_input,
                "result": ex.result,
                "retryable": bool(
                    isinstance(ex.result, dict) and ex.result.get("retryable") is True
                ),
                "failure_type": (
                    ex.result.get("failure_type")
                    if isinstance(ex.result, dict)
                    else (
                        "permanent"
                        if ex.status == "succeeded"
                        and _provider_result_failed(ex.result)
                        else None
                    )
                ),
                "attempt_count": (
                    ex.result.get("attempt_count")
                    if isinstance(ex.result, dict)
                    and isinstance(ex.result.get("attempt_count"), int)
                    else 0
                ),
                "error": (
                    ex.error
                    or (
                        str(
                            ex.result.get("error")
                            or ex.result.get("message")
                            or "The provider rejected the action."
                        )
                        if ex.status == "succeeded"
                        and _provider_result_failed(ex.result)
                        and isinstance(ex.result, dict)
                        else None
                    )
                ),
                "detail": (
                    "The provider rejected this action; it was not successfully executed."
                    if ex.status == "succeeded" and _provider_result_failed(ex.result)
                    else ex.detail
                ),
                "created_at": ex.created_at,
            }
            for ex, rule, ticket in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/executions/{execution_id}/approve", dependencies=[Depends(require_csrf)])
def approve_automation_execution(
    execution_id: uuid.UUID, db: DbSession, user: CurrentUser
):
    """Approve one pending automation execution and enqueue its external write."""
    execution = db.scalar(
        select(AutomationExecution)
        .where(
            AutomationExecution.id == execution_id,
            AutomationExecution.user_id == user.id,
        )
        .with_for_update()
    )
    if execution is None:
        raise HTTPException(404, "Automation execution not found")
    if execution.status != "pending_approval":
        raise HTTPException(409, "Only pending automation executions can be approved")
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == execution.rule_id,
            AutomationRule.user_id == user.id,
        )
    )
    if rule is None or rule.execution_mode != "approval":
        raise HTTPException(409, "The automation rule is no longer approval-required")
    execution.status = "approved"
    decision_metadata = (
        dict(execution.result) if isinstance(execution.result, dict) else {}
    )
    decision_metadata.update(
        {
            "decision": "approved",
            "decision_at": datetime.now(timezone.utc).isoformat(),
            "decision_by": str(user.id),
        }
    )
    execution.result = decision_metadata
    execution.detail = "Approved by workspace user; waiting for worker execution."
    db.commit()
    try:
        from app.workers.tasks import execute_automation

        task = execute_automation.apply_async(
            args=[str(execution.id)], task_id=f"automation-{execution.id}"
        )
        execution.celery_task_id = task.id
        db.commit()
    except Exception as exc:
        db.rollback()
        failed = db.get(AutomationExecution, execution_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = "Approved action could not be queued: " + str(exc)[:1800]
            failed.detail = "Approval was recorded, but execution could not be queued."
            failed.completed_at = datetime.now(timezone.utc)
            db.commit()
        logger.exception(
            "Could not enqueue approved automation execution %s", execution_id
        )
        raise HTTPException(
            503, "Approval recorded but the automation worker could not be queued"
        ) from exc
    return {
        "id": str(execution.id),
        "status": execution.status,
        "detail": execution.detail,
    }


@router.post("/executions/{execution_id}/deny", dependencies=[Depends(require_csrf)])
def deny_automation_execution(
    execution_id: uuid.UUID, db: DbSession, user: CurrentUser
):
    """Reject a pending automation execution without performing its action."""
    execution = db.scalar(
        select(AutomationExecution)
        .where(
            AutomationExecution.id == execution_id,
            AutomationExecution.user_id == user.id,
        )
        .with_for_update()
    )
    if execution is None:
        raise HTTPException(404, "Automation execution not found")
    if execution.status != "pending_approval":
        raise HTTPException(409, "Only pending automation executions can be denied")
    execution.status = "denied"
    decision_metadata = (
        dict(execution.result) if isinstance(execution.result, dict) else {}
    )
    decision_metadata.update(
        {
            "decision": "denied",
            "decision_at": datetime.now(timezone.utc).isoformat(),
            "decision_by": str(user.id),
        }
    )
    execution.result = decision_metadata
    execution.detail = "Rejected by workspace user. No external action was performed."
    execution.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "id": str(execution.id),
        "status": execution.status,
        "detail": execution.detail,
    }


@router.post("/executions/{execution_id}/retry", dependencies=[Depends(require_csrf)])
def retry_automation_execution(
    execution_id: uuid.UUID, db: DbSession, user: CurrentUser
):
    """Retry a previously approved automation only after safe transient failure."""
    execution = db.scalar(
        select(AutomationExecution)
        .where(
            AutomationExecution.id == execution_id,
            AutomationExecution.user_id == user.id,
        )
        .with_for_update()
    )
    if execution is None:
        raise HTTPException(404, "Automation execution not found")
    result = execution.result if isinstance(execution.result, dict) else {}
    if execution.status != "failed" or result.get("retryable") is not True:
        raise HTTPException(
            409,
            "This execution is not eligible for manual retry. Only confirmed transient provider failures can be retried safely.",
        )
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == execution.rule_id,
            AutomationRule.user_id == user.id,
        )
    )
    if rule is None or rule.execution_mode not in {"approval", "auto"}:
        raise HTTPException(
            409, "The automation rule is unavailable or has an invalid execution mode."
        )
    if str(execution.action_type or "").upper() in {
        "SLACK_CHAT_POST_MESSAGE",
        "SLACK_REPLY_TO_MESSAGE",
    }:
        arguments = (
            execution.action_input if isinstance(execution.action_input, dict) else {}
        )
        if not any(
            isinstance(arguments.get(key), str) and arguments[key].strip()
            for key in (
                "text",
                "message",
                "content",
                "message_text",
                "markdown_text",
                "message_content",
                "body",
                "content_text",
            )
        ):
            raise HTTPException(
                409,
                "Slack message text is missing. Edit the rule and create a new execution.",
            )
    # Preserve the rule's explicit execution mode. Approval-mode actions stay
    # behind the already-granted approval; automatic mode is queued as configured.
    execution.status = "approved" if rule.execution_mode == "approval" else "queued"
    execution.error = None
    execution.detail = "Previously approved action queued for manual retry."
    execution.completed_at = None
    db.commit()
    try:
        from app.workers.tasks import execute_automation

        attempt = int(result.get("attempt_count") or 0) + 1
        task = execute_automation.apply_async(
            args=[str(execution.id)],
            task_id=f"automation-{execution.id}-retry-{attempt}",
        )
        execution.celery_task_id = task.id
        db.commit()
    except Exception as exc:
        db.rollback()
        current = db.get(AutomationExecution, execution_id)
        if current is not None:
            current.status = "failed"
            current.error = "Manual retry could not be queued: " + str(exc)[:1800]
            current.detail = "The previously approved action could not be queued."
            db.commit()
        raise HTTPException(503, "Retry could not be queued") from exc
    return {
        "id": str(execution.id),
        "status": execution.status,
        "detail": execution.detail,
    }


@router.get("/runs")
def list_workflow_runs(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status_filter: str | None = Query(None, alias="status", max_length=30),
):
    query = (
        select(TicketWorkflowRun, SupportTicket)
        .join(SupportTicket, SupportTicket.id == TicketWorkflowRun.ticket_id)
        .where(TicketWorkflowRun.user_id == user.id, SupportTicket.user_id == user.id)
    )
    if status_filter:
        query = query.where(TicketWorkflowRun.status == status_filter)
    rows = db.execute(
        query.order_by(TicketWorkflowRun.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [
            {
                "id": str(run.id),
                "ticket_id": str(ticket.id),
                "ticket_subject": ticket.subject,
                "ticket_status": ticket.status,
                "source": ticket.source,
                "priority": ticket.priority,
                "category": ticket.category,
                "status": run.status,
                "stages": run.stages or [],
                "error_message": run.error_message,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
                "created_at": run.created_at,
                "updated_at": run.updated_at,
            }
            for run, ticket in rows
        ],
        "total": db.scalar(
            select(func.count())
            .select_from(TicketWorkflowRun)
            .where(
                TicketWorkflowRun.user_id == user.id,
                *([TicketWorkflowRun.status == status_filter] if status_filter else []),
            )
        )
        or 0,
        "limit": limit,
        "offset": offset,
    }


@router.get("/runs/{run_id}")
def get_workflow_run(run_id: uuid.UUID, db: DbSession, user: CurrentUser):
    row = db.execute(
        select(TicketWorkflowRun, SupportTicket)
        .join(SupportTicket, SupportTicket.id == TicketWorkflowRun.ticket_id)
        .where(
            TicketWorkflowRun.id == run_id,
            TicketWorkflowRun.user_id == user.id,
            SupportTicket.user_id == user.id,
        )
    ).first()
    if row is None:
        raise HTTPException(404, "Workflow run not found")
    run, ticket = row
    return {
        "id": str(run.id),
        "ticket_id": str(ticket.id),
        "ticket_subject": ticket.subject,
        "ticket_status": ticket.status,
        "source": ticket.source,
        "priority": ticket.priority,
        "category": ticket.category,
        "status": run.status,
        "stages": run.stages or [],
        "error_message": run.error_message,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "created_at": run.created_at,
        "updated_at": run.updated_at,
    }
