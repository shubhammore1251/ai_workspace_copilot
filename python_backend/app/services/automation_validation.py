"""Server-side validation for user-configured Composio automation arguments."""

import json
from typing import Any

from jsonschema.validators import validator_for

from app.services.composio_client import get_tools
from app.services.composio_client import get_composio_client

MAX_ARGUMENT_BYTES = 32 * 1024
MAX_ARGUMENT_DEPTH = 12
MAX_ARGUMENT_NODES = 2_000


def _tool_value(tool: Any, key: str) -> Any:
    return tool.get(key) if isinstance(tool, dict) else getattr(tool, key, None)


def _schema_from_tool(tool: Any) -> dict[str, Any] | None:
    args_schema = _tool_value(tool, "args_schema")
    if args_schema is not None:
        for method_name in ("model_json_schema", "schema"):
            method = getattr(args_schema, method_name, None)
            if callable(method):
                schema = method()
                if isinstance(schema, dict):
                    return schema
    for key in ("input_parameters", "input_schema", "parameters"):
        schema = _tool_value(tool, key)
        if hasattr(schema, "model_dump"):
            schema = schema.model_dump()
        elif hasattr(schema, "dict"):
            schema = schema.dict()
        if isinstance(schema, dict):
            return schema
    return None


def _check_json_limits(value: Any) -> None:
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Action input must contain valid JSON values only.") from exc
    if len(encoded) > MAX_ARGUMENT_BYTES:
        raise ValueError("Action input exceeds the 32 KB limit.")

    nodes = 0
    stack = [(value, 0)]
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > MAX_ARGUMENT_NODES:
            raise ValueError("Action input contains too many values.")
        if depth > MAX_ARGUMENT_DEPTH:
            raise ValueError("Action input is nested too deeply.")
        if isinstance(current, dict):
            if any(not isinstance(key, str) or len(key) > 256 for key in current):
                raise ValueError("Action input contains an invalid property name.")
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)


def _validate_non_empty_required_values(
    value: Any, schema: dict[str, Any], path: str = "arguments"
) -> None:
    """Reject blank strings/empty arrays for required action input fields."""
    properties = schema.get("properties")
    if not isinstance(properties, dict) or not isinstance(value, dict):
        return
    required = schema.get("required", [])
    if not isinstance(required, list):
        required = []
    for key in required:
        if not isinstance(key, str) or key not in value:
            continue
        current = value[key]
        location = f"{path}.{key}"
        if isinstance(current, str) and not current.strip():
            raise ValueError(f"Required action input {location} cannot be blank.")
        if isinstance(current, list) and not current:
            raise ValueError(f"Required action input {location} cannot be empty.")
        child_schema = properties.get(key)
        if isinstance(child_schema, dict) and isinstance(current, dict):
            _validate_non_empty_required_values(current, child_schema, location)


def validate_automation_arguments(
    connection, action_name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """Fetch the authoritative action schema and validate arguments fail-closed."""
    if not isinstance(arguments, dict):
        raise ValueError("Action input must be a JSON object.")
    _check_json_limits(arguments)

    user_id = connection.composio_user_id
    if not user_id:
        raise ValueError("Connected account is missing its Composio user identifier.")
    tools = get_tools(get_composio_client(), user_id, tools=[action_name.upper()])
    if isinstance(tools, dict):
        tools = tools.get("items") or tools.get("tools") or [tools]
    tool = next(
        (
            item
            for item in (tools or [])
            if str(_tool_value(item, "name") or _tool_value(item, "slug") or "").upper()
            == action_name.upper()
        ),
        None,
    )
    schema = _schema_from_tool(tool) if tool is not None else None
    if not isinstance(schema, dict):
        raise ValueError(
            "The selected integration action does not expose a verifiable input schema."
        )

    try:
        validator_class = validator_for(schema)
        validator_class.check_schema(schema)
        validator = validator_class(
            schema, format_checker=validator_class.FORMAT_CHECKER
        )
        errors = sorted(
            validator.iter_errors(arguments), key=lambda error: list(error.path)
        )
    except Exception as exc:
        raise ValueError("The integration returned an invalid input schema.") from exc
    if errors:
        first = errors[0]
        location = ".".join(str(part) for part in first.path) or "input"
        raise ValueError(f"Invalid action input at {location}: {first.message}")
    _validate_non_empty_required_values(arguments, schema)
    return arguments
