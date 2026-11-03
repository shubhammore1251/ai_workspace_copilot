from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

_CONTEXT: ContextVar[dict[str, str] | None] = ContextVar("awc_execution_log_context", default=None)
_LOCK = threading.Lock()
_HANDLER_INSTALLED = False
_SAFE_ID = re.compile(r"[^A-Za-z0-9_.-]+")


def _safe_component(value: Any, fallback: str) -> str:
    text = _SAFE_ID.sub("_", str(value or "")).strip("._-")
    return text[:120] or fallback


def _log_root() -> Path:
    configured = os.getenv("AWC_LOG_DIR", "logs")
    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


class _ExecutionFileHandler(logging.Handler):
    """Write logs emitted during a bound workflow to its date/user/execution file."""
    def emit(self, record: logging.LogRecord) -> None:
        context = _CONTEXT.get()
        if not context:
            return
        try:
            now = datetime.now(timezone.utc)
            date_dir = now.strftime("%Y-%m-%d")
            user_dir = f"USR-{_safe_component(context.get('user_id'), 'system')}"
            workflow = _safe_component(context.get("workflow"), "conversation")
            execution_id = _safe_component(context.get("execution_id"), "execution")
            if workflow == "conversation":
                leaf = f"CON-{_safe_component(context.get('conversation_id'), 'unknown')}"
            elif workflow == "ticket":
                leaf = f"TICKET-{_safe_component(context.get('ticket_id'), 'unknown')}"
            else:
                leaf = f"{workflow.upper()}-{execution_id}"
            directory = _log_root() / date_dir / user_dir / leaf
            directory.mkdir(parents=True, exist_ok=True)
            entry = {
                "timestamp": now.isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "execution_id": context.get("execution_id"),
                "workflow": context.get("workflow"),
                "user_id": context.get("user_id"),
                "conversation_id": context.get("conversation_id"),
                "ticket_id": context.get("ticket_id"),
                "task_name": context.get("task_name"),
                "task_id": context.get("task_id"),
                "entity_type": context.get("entity_type"),
                "entity_id": context.get("entity_id"),
            }
            if record.exc_info:
                entry["exception"] = logging.Formatter().formatException(record.exc_info)
            with _LOCK:
                with (directory / "execution.jsonl").open("a", encoding="utf-8") as file:
                    file.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        except Exception:
            # Diagnostics must never break an application request.
            return


def _ensure_handler() -> None:
    global _HANDLER_INSTALLED
    if _HANDLER_INSTALLED:
        return
    with _LOCK:
        if _HANDLER_INSTALLED:
            return
        root_logger = logging.getLogger()
        # INFO events were being filtered by Python's default WARNING root level
        # in environments that did not configure logging (for example, some
        # direct Uvicorn/import setups). Set the level explicitly so both timing
        # and lifecycle events are emitted and persisted.
        if root_logger.level > logging.INFO:
            root_logger.setLevel(logging.INFO)

        # Ensure there is a visible console handler even when the app is launched
        # outside the usual `uvicorn ...` CLI logging configuration.
        if not any(getattr(existing, "_awc_console_handler", False) for existing in root_logger.handlers):
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
            console_handler._awc_console_handler = True  # type: ignore[attr-defined]
            root_logger.addHandler(console_handler)

        handler = _ExecutionFileHandler()
        handler.setLevel(logging.INFO)
        root_logger.addHandler(handler)
        _HANDLER_INSTALLED = True


@contextmanager
def execution_log_context(
    *, user_id: Any, conversation_id: Any = None, ticket_id: Any = None,
    workflow: str = "conversation", execution_id: Any = None,
) -> Iterator[None]:
    """Route logs from one workflow into its date/user/conversation log file."""
    _ensure_handler()
    context = {
        "user_id": str(user_id) if user_id is not None else "system",
        "conversation_id": str(conversation_id) if conversation_id is not None else "",
        "ticket_id": str(ticket_id) if ticket_id is not None else "",
        "workflow": workflow,
        "execution_id": str(execution_id or "run"),
    }
    token = _CONTEXT.set(context)
    try:
        yield
    finally:
        _CONTEXT.reset(token)




def bind_celery_task_context(
    *, task_name: str, task_id: str, entity_type: str = "task",
    entity_id: Any = None, user_id: Any = None,
    conversation_id: Any = None, ticket_id: Any = None,
):
    """Set task context for the lifetime of a Celery task; returns reset token."""
    _ensure_handler()
    context = {
        "user_id": str(user_id) if user_id is not None else "system",
        "conversation_id": str(conversation_id) if conversation_id is not None else "",
        "ticket_id": str(ticket_id) if ticket_id is not None else "",
        "workflow": _safe_component(task_name.replace("awc.", ""), "celery_task"),
        "execution_id": str(task_id or "unknown"),
        "task_name": str(task_name),
        "task_id": str(task_id),
        "entity_type": str(entity_type),
        "entity_id": str(entity_id) if entity_id is not None else "",
    }
    return _CONTEXT.set(context)



@contextmanager
def celery_task_log_context(
    *, task_name: str, task_id: str, entity_type: str = "task",
    entity_id: Any = None, user_id: Any = None,
    conversation_id: Any = None, ticket_id: Any = None,
) -> Iterator[None]:
    """Bind one Celery task to its own structured execution log context."""
    _ensure_handler()
    context = {
        "user_id": str(user_id) if user_id is not None else "system",
        "conversation_id": str(conversation_id) if conversation_id is not None else "",
        "ticket_id": str(ticket_id) if ticket_id is not None else "",
        "workflow": _safe_component(task_name.replace("awc.", ""), "celery_task"),
        "execution_id": str(task_id or "unknown"),
        "task_name": str(task_name),
        "task_id": str(task_id),
        "entity_type": str(entity_type),
        "entity_id": str(entity_id) if entity_id is not None else "",
    }
    token = _CONTEXT.set(context)
    try:
        yield
    finally:
        _CONTEXT.reset(token)


def log_task_event(event: str, *, task_name: str, task_id: str,
                   entity_type: str = "task", entity_id: Any = None,
                   status: str = "info", elapsed_ms: float | None = None,
                   details: dict[str, Any] | None = None) -> None:
    """Emit a consistent, privacy-conscious Celery lifecycle event."""
    safe = {
        key: value for key, value in (details or {}).items()
        if key not in {"query", "prompt", "content", "document_text", "response_text",
                       "email", "body", "arguments", "action_input"}
    }
    fields = [
        f"event={_safe_component(event, 'event')}",
        f"task={_safe_component(task_name, 'unknown')}",
        f"task_id={_safe_component(task_id, 'unknown')}",
        f"entity_type={_safe_component(entity_type, 'task')}",
    ]
    if entity_id is not None:
        fields.append(f"entity_id={_safe_component(entity_id, 'unknown')}")
    fields.append(f"status={_safe_component(status, 'info')}")
    if elapsed_ms is not None:
        fields.append(f"elapsed_ms={elapsed_ms:.2f}")
    if safe:
        fields.append("details=" + json.dumps(safe, ensure_ascii=False, default=str, separators=(",", ":")))
    logger = logging.getLogger("app.celery")
    level = logging.ERROR if status == "failed" else logging.INFO
    logger.log(level, " ".join(fields))


def log_execution_event(
    event: str, *, user_id: Any, conversation_id: Any = None,
    ticket_id: Any = None, workflow: str = "conversation",
    status: str = "info", agent: str | None = None,
    elapsed_ms: float | None = None, details: dict[str, Any] | None = None,
) -> None:
    """Emit concise console lifecycle events; the active context writes them to JSONL."""
    logger = logging.getLogger("app.execution")
    parts = [f"execution event={_safe_component(event, 'event')}", f"status={_safe_component(status, 'info')}"]
    if agent:
        parts.append(f"agent={_safe_component(agent, 'unknown')}")
    parts.append(f"user_id={_safe_component(user_id, 'system')}")
    if conversation_id is not None:
        parts.append(f"conversation_id={_safe_component(conversation_id, 'unknown')}")
    if ticket_id is not None:
        parts.append(f"ticket_id={_safe_component(ticket_id, 'unknown')}")
    if elapsed_ms is not None:
        parts.append(f"elapsed_ms={elapsed_ms:.2f}")
    if details:
        safe_details = {k: v for k, v in details.items() if k not in {"query", "prompt", "content", "document_text", "response_text"}}
        parts.append("details=" + json.dumps(safe_details, ensure_ascii=False, default=str, separators=(",", ":")))
    level = logging.ERROR if status == "failed" else logging.INFO
    if _CONTEXT.get() is None:
        # Lifecycle events can be emitted just before/after the workflow context;
        # bind briefly so those events are persisted to the same hierarchy too.
        with execution_log_context(
            user_id=user_id,
            conversation_id=conversation_id,
            ticket_id=ticket_id,
            workflow=workflow,
            execution_id="lifecycle",
        ):
            logger.log(level, " ".join(parts))
    else:
        logger.log(level, " ".join(parts))
