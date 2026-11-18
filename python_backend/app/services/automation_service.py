from __future__ import annotations

import copy
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.automation_rule import AutomationExecution, AutomationRule
from app.models.connector_connection import ConnectorConnection
from app.models.integration_catalog import IntegrationCatalog, IntegrationActionCatalog
from app.models.support_ticket import SupportTicket
from app.tools.registry import classify_tool_name, provider_for_tool_name

SUPPORTED_EVENTS = {
    "ticket_created",
    "ticket_urgent",
    "ticket_escalated",
    "ticket_resolved",
}
CONDITION_FIELDS = {"category", "priority", "status", "source"}
CONDITION_OPERATORS = {
    "equals",
    "not_equals",
    "contains",
    "not_contains",
    "is_empty",
    "is_not_empty",
}


def validate_conditions(conditions: Any) -> dict[str, Any]:
    """Validate the persisted condition document. Empty conditions match all tickets."""
    if conditions is None:
        return {"logic": "all", "rules": []}
    if not isinstance(conditions, dict):
        raise ValueError("Conditions must be an object.")
    logic = conditions.get("logic", "all")
    rules = conditions.get("rules", [])
    if logic not in {"all", "any"}:
        raise ValueError("Condition logic must be 'all' or 'any'.")
    if not isinstance(rules, list) or len(rules) > 20:
        raise ValueError("Conditions must contain at most 20 rules.")
    normalized = []
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Each condition must be an object.")
        field = rule.get("field")
        operator = rule.get("operator")
        value = rule.get("value")
        if field not in CONDITION_FIELDS:
            raise ValueError(f"Unsupported ticket condition field: {field!r}.")
        if operator not in CONDITION_OPERATORS:
            raise ValueError(f"Unsupported condition operator: {operator!r}.")
        if operator not in {"is_empty", "is_not_empty"} and (
            not isinstance(value, (str, int, float, bool))
            or isinstance(value, str)
            and not value.strip()
        ):
            raise ValueError("Condition values must be non-empty scalar values.")
        normalized.append({"field": field, "operator": operator, "value": value})
    return {"logic": logic, "rules": normalized}


def conditions_match(conditions: Any, ticket: SupportTicket) -> bool:
    document = validate_conditions(conditions)
    rules = document["rules"]
    if not rules:
        return True
    results = []
    for rule in rules:
        actual = getattr(ticket, rule["field"], None)
        expected = rule.get("value")
        operator = rule["operator"]
        actual_text = str(actual or "").casefold()
        expected_text = str(expected or "").casefold()
        if operator == "equals":
            matched = actual_text == expected_text
        elif operator == "not_equals":
            matched = actual_text != expected_text
        elif operator == "contains":
            matched = expected_text in actual_text
        elif operator == "not_contains":
            matched = expected_text not in actual_text
        elif operator == "is_empty":
            matched = actual is None or not str(actual).strip()
        else:
            matched = actual is not None and bool(str(actual).strip())
        results.append(matched)
    return all(results) if document["logic"] == "all" else any(results)


def _render(value: Any, ticket: SupportTicket) -> Any:
    if isinstance(value, dict):
        return {key: _render(item, ticket) for key, item in value.items()}
    if isinstance(value, list):
        return [_render(item, ticket) for item in value]
    if isinstance(value, str):
        replacements = {
            "{{ticket.id}}": str(ticket.id),
            "{{ticket.subject}}": ticket.subject,
            "{{ticket.body}}": ticket.body,
            "{{ticket.customer_email}}": ticket.customer_email or "",
            "{{ticket.priority}}": ticket.priority,
            "{{ticket.status}}": ticket.status,
            "{{ticket.category}}": ticket.category or "",
        }
        for token, replacement in replacements.items():
            value = value.replace(token, replacement)
    return value


def dispatch_ticket_event(db: Session, ticket: SupportTicket, event: str) -> int:
    """Persist matching automation runs, then enqueue each run for Celery execution.

    Approval-mode rules are persisted as pending_approval and never dispatched
    to Celery until an authenticated user explicitly approves the execution.
    """
    if event not in SUPPORTED_EVENTS:
        return 0

    logger = logging.getLogger(__name__)
    rules = db.scalars(
        select(AutomationRule).where(
            AutomationRule.user_id == ticket.user_id,
            AutomationRule.trigger_event == event,
            AutomationRule.is_enabled.is_(True),
        )
    ).all()

    logger.info(
        "Automation dispatch: event=%s ticket_id=%s user_id=%s enabled_rules=%d",
        event,
        ticket.id,
        ticket.user_id,
        len(rules),
    )
    queued_ids: list[uuid.UUID] = []
    created = 0
    for rule in rules:
        already = db.scalar(
            select(AutomationExecution.id).where(
                AutomationExecution.rule_id == rule.id,
                AutomationExecution.ticket_id == ticket.id,
                AutomationExecution.trigger_event == event,
            )
        )
        if already:
            continue

        try:
            if not conditions_match(rule.conditions, ticket):
                db.add(
                    AutomationExecution(
                        user_id=ticket.user_id,
                        rule_id=rule.id,
                        ticket_id=ticket.id,
                        trigger_event=event,
                        connection_id=rule.connection_id,
                        action_type=rule.tool_name,
                        status="skipped",
                        detail=(
                            "Rule conditions did not match this ticket. "
                            f"Ticket category={ticket.category!r}, "
                            f"priority={ticket.priority!r}, status={ticket.status!r}, "
                            f"source={ticket.source!r}."
                        ),
                        completed_at=datetime.now(timezone.utc),
                    )
                )
                created += 1
                logger.info(
                    "Automation rule skipped: rule_id=%s ticket_id=%s event=%s "
                    "category=%r priority=%r",
                    rule.id,
                    ticket.id,
                    event,
                    ticket.category,
                    ticket.priority,
                )
                continue
        except ValueError:
            db.add(
                AutomationExecution(
                    user_id=ticket.user_id,
                    rule_id=rule.id,
                    ticket_id=ticket.id,
                    trigger_event=event,
                    status="failed",
                    detail="Automation rule contains invalid conditions and was not executed.",
                    error="Invalid automation conditions.",
                    completed_at=datetime.now(timezone.utc),
                )
            )
            created += 1
            continue

        connection = db.scalar(
            select(ConnectorConnection).where(
                ConnectorConnection.id == rule.connection_id,
                ConnectorConnection.user_id == ticket.user_id,
                ConnectorConnection.provider == rule.provider,
                ConnectorConnection.status == "connected",
                ConnectorConnection.connected_account_id.is_not(None),
                ConnectorConnection.purpose == "general",
            )
        )
        integration = db.get(IntegrationCatalog, rule.provider)
        action_entry = db.get(IntegrationActionCatalog, rule.tool_name.strip().upper())
        if (
            connection is None
            or integration is None
            or integration.status != "active"
            or not integration.is_enabled
            or not integration.is_implemented
            or action_entry is None
            or not action_entry.is_enabled
            or provider_for_tool_name(rule.tool_name) != rule.provider
            or classify_tool_name(rule.tool_name, rule.provider) != "write"
        ):
            db.add(
                AutomationExecution(
                    user_id=ticket.user_id,
                    rule_id=rule.id,
                    ticket_id=ticket.id,
                    trigger_event=event,
                    connection_id=rule.connection_id,
                    action_type=rule.tool_name,
                    status="failed",
                    detail="Connected account unavailable or action rejected by write-action policy.",
                    error="Connected account unavailable or action rejected by write-action policy.",
                    completed_at=datetime.now(timezone.utc),
                )
            )
            created += 1
            continue

        try:
            arguments = _render(copy.deepcopy(rule.arguments_template), ticket)
            if str(rule.provider or "").strip().lower() == "hubspot":
                from app.services.hubspot_automation_service import (
                    build_hubspot_automation_arguments,
                )

                arguments = build_hubspot_automation_arguments(
                    rule.tool_name, arguments, ticket=ticket
                )
            if str(rule.tool_name or "").strip().upper() in {
                "SLACK_CHAT_POST_MESSAGE",
                "SLACK_REPLY_TO_MESSAGE",
            }:
                message_keys = (
                    "text",
                    "message",
                    "content",
                    "message_text",
                    "markdown_text",
                    "message_content",
                    "body",
                    "content_text",
                )
                if not any(
                    isinstance(arguments.get(key), str) and arguments[key].strip()
                    for key in message_keys
                ):
                    # Keep the generated text in the approved execution payload so
                    # the reviewer sees exactly what will be sent.
                    arguments["text"] = (
                        "🚨 *Support ticket notification*\n"
                        f"*Ticket:* {ticket.subject}\n"
                        f"*Ticket ID:* {ticket.id}\n"
                        f"*Priority:* {ticket.priority}\n"
                        f"*Status:* {ticket.status}\n"
                        f"*Customer:* {ticket.customer_email or 'Not provided'}\n\n"
                        f"{(ticket.body or '').strip()[:2500]}"
                    )
            approval_required = (rule.execution_mode or "approval") == "approval"
            execution = AutomationExecution(
                user_id=ticket.user_id,
                rule_id=rule.id,
                ticket_id=ticket.id,
                trigger_event=event,
                connection_id=connection.id,
                action_type=rule.tool_name,
                action_input=arguments,
                status="pending_approval" if approval_required else "queued",
                result=(
                    None
                    if approval_required
                    else {
                        "decision": "automatic",
                        "decision_at": datetime.now(timezone.utc).isoformat(),
                    }
                ),
                detail=(
                    "Waiting for human approval before executing this integration action."
                    if approval_required
                    else "Matching rule queued for automatic execution."
                ),
            )
            db.add(execution)
            db.flush()
            if not approval_required:
                queued_ids.append(execution.id)
            created += 1
            logger.info(
                "Automation execution prepared: rule_id=%s execution_id=%s mode=%s status=%s",
                rule.id,
                execution.id,
                rule.execution_mode or "approval",
                execution.status,
            )
        except Exception as exc:
            db.add(
                AutomationExecution(
                    user_id=ticket.user_id,
                    rule_id=rule.id,
                    ticket_id=ticket.id,
                    trigger_event=event,
                    connection_id=rule.connection_id,
                    action_type=rule.tool_name,
                    status="failed",
                    detail="Unable to prepare automation execution.",
                    error=str(exc)[:2000],
                    completed_at=datetime.now(timezone.utc),
                )
            )
            created += 1

    # Commit execution records before publishing tasks. This guarantees that a
    # worker can always load the execution it was asked to process.
    db.commit()

    for execution_id in queued_ids:
        try:
            from app.workers.tasks import execute_automation

            task = execute_automation.apply_async(
                args=[str(execution_id)],
                task_id=f"automation-{execution_id}",
            )
            execution = db.get(AutomationExecution, execution_id)
            if execution is not None:
                execution.celery_task_id = task.id
                db.commit()
                logging.getLogger(__name__).info(
                    "Automation task queued: execution_id=%s celery_task_id=%s",
                    execution_id,
                    task.id,
                )
        except Exception as exc:
            db.rollback()
            execution = db.get(AutomationExecution, execution_id)
            if execution is not None:
                execution.status = "failed"
                execution.error = (
                    "Automation worker could not be queued: " + str(exc)[:1800]
                )
                execution.detail = "Execution failed before the action started."
                execution.completed_at = datetime.now(timezone.utc)
                db.commit()
            logging.getLogger(__name__).exception(
                "Could not enqueue automation execution %s", execution_id
            )

    return created


def dispatch_ticket_event_safely(db: Session, ticket: SupportTicket, event: str) -> int:
    """Automation failures must never roll back an already-persisted ticket action."""
    logger = logging.getLogger(__name__)
    try:
        return dispatch_ticket_event(db, ticket, event)
    except Exception:
        db.rollback()
        logger.exception(
            "Automation event dispatch failed event=%s ticket_id=%s", event, ticket.id
        )
        return 0
