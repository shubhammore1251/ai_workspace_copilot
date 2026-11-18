"""User-friendly HubSpot automation argument construction.

The rule stores only the fields selected in the Automation Builder. Provider-specific
IDs, timestamps and note associations are constructed server-side at dispatch time.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.services.pending_action_service import (
    HUBSPOT_TICKET_PIPELINE_ID,
    HUBSPOT_TICKET_STAGE_IDS,
)

HUBSPOT_STAGE_LABELS = {
    "new": "New",
    "in progress": "In progress",
    "pending": "Pending",
    "resolved": "Resolved",
    "closed": "Closed",
}


def _stage_id(value: Any, *, default: str | None = None) -> str:
    label = str(value or default or "").strip().casefold()
    if not label:
        raise ValueError("Choose a HubSpot ticket stage.")
    stage_id = HUBSPOT_TICKET_STAGE_IDS.get(label)
    if stage_id is None:
        raise ValueError(
            "Unsupported HubSpot stage. Choose New, In progress, Pending, Resolved or Closed."
        )
    return stage_id


def build_hubspot_automation_arguments(
    tool_name: str,
    config: dict[str, Any],
    *,
    ticket: Any | None = None,
) -> dict[str, Any]:
    """Convert the Automation Builder's friendly configuration into Composio input."""
    name = str(tool_name or "").strip().upper()
    if not isinstance(config, dict):
        raise ValueError("HubSpot automation configuration must be an object.")

    if name == "HUBSPOT_CREATE_TICKET":
        subject = str(config.get("subject") or "").strip()
        description = str(config.get("description") or "").strip()
        if not subject:
            subject = str(getattr(ticket, "subject", "") or "").strip()
        if not description:
            description = str(getattr(ticket, "body", "") or "").strip()
        if not subject:
            raise ValueError("A ticket subject is required to create a HubSpot ticket.")
        stage = _stage_id(config.get("stage"), default="pending")
        # HUBSPOT_CREATE_TICKET exposes these fields at the top level in
        # Composio's action schema. Do not wrap them in HubSpot REST's
        # {properties: {...}} request envelope; Composio rejects that wrapper.
        return {
            "subject": subject[:300],
            "content": description[:20000],
            "hs_pipeline": HUBSPOT_TICKET_PIPELINE_ID,
            "hs_pipeline_stage": stage,
        }

    if name == "HUBSPOT_UPDATE_TICKET":
        external_id = str(config.get("hubspot_ticket_id") or "").strip()
        if not external_id:
            raise ValueError("Select a HubSpot ticket to update.")
        properties: dict[str, Any] = {}
        subject = str(config.get("subject") or "").strip()
        description = str(config.get("description") or "").strip()
        stage = str(config.get("stage") or "").strip()
        if subject:
            properties["subject"] = subject[:300]
        if description:
            properties["content"] = description[:20000]
        if stage:
            properties["hs_pipeline_stage"] = _stage_id(stage)
            properties["hs_pipeline"] = HUBSPOT_TICKET_PIPELINE_ID
        if not properties:
            raise ValueError("Enter at least one ticket field to update.")
        return {"ticket_id": external_id, "properties": properties}

    if name == "HUBSPOT_CREATE_NOTE":
        external_id = str(config.get("hubspot_ticket_id") or "").strip()
        note_body = str(config.get("note_body") or "").strip()
        if not external_id:
            raise ValueError("Select a HubSpot ticket for the internal note.")
        if not note_body:
            raise ValueError("Internal note content is required.")
        return {
            "hs_note_body": note_body[:65536],
            "hs_timestamp": datetime.now(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
            "associations": [
                {
                    "to": {"id": external_id},
                    "types": [
                        {
                            "associationCategory": "HUBSPOT_DEFINED",
                            "associationTypeId": 228,
                        }
                    ],
                }
            ],
        }

    raise ValueError(f"Unsupported HubSpot automation action: {name}.")


def hubspot_rule_validation_arguments(
    tool_name: str, config: dict[str, Any]
) -> dict[str, Any]:
    """Build schema-valid representative provider arguments for rule validation."""
    name = str(tool_name or "").strip().upper()
    if name == "HUBSPOT_CREATE_TICKET":
        safe_config = {
            "subject": config.get("subject") or "Automation validation subject",
            "description": config.get("description")
            or "Automation validation description",
            "stage": config.get("stage") or "pending",
        }
        return build_hubspot_automation_arguments(name, safe_config)
    if name == "HUBSPOT_UPDATE_TICKET":
        safe_config = dict(config)
        safe_config.setdefault("hubspot_ticket_id", "validation-ticket-id")
        return build_hubspot_automation_arguments(name, safe_config)
    if name == "HUBSPOT_CREATE_NOTE":
        safe_config = dict(config)
        safe_config.setdefault("hubspot_ticket_id", "validation-ticket-id")
        safe_config.setdefault("note_body", "Automation validation note")
        return build_hubspot_automation_arguments(name, safe_config)
    return config
