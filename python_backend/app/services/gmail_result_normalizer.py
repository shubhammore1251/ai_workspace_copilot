"""Normalize Gmail/Composio message payloads into readable email records."""

import base64
import binascii
import re
from html.parser import HTMLParser
from typing import Any


class _EmailHTMLTextParser(HTMLParser):
    """Extract readable text from HTML email bodies without executing markup."""

    _IGNORED = {"script", "style", "head", "title"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self._IGNORED:
            self._ignored_depth += 1
        elif tag.lower() in {"p", "div", "br", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._IGNORED and self._ignored_depth:
            self._ignored_depth -= 1
        elif tag.lower() in {"p", "div", "li", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._ignored_depth and data.strip():
            self.parts.append(data.strip())


def _clean_email_text(value: str) -> str:
    if "<" not in value or ">" not in value:
        return " ".join(value.split())
    parser = _EmailHTMLTextParser()
    try:
        parser.feed(value)
        return " ".join(" ".join(parser.parts).split())
    except Exception:
        return " ".join(re.sub(r"<[^>]+>", " ", value).split())


def _decode_gmail_body(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return ""
    try:
        padded = value + ("=" * (-len(value) % 4))
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode(
            "utf-8", errors="replace"
        )
        # A plain-text body is not necessarily base64. Avoid returning binary-like
        # garbage when Composio has already decoded the payload.
        if "\x00" in decoded:
            return _clean_email_text(value)
    except (ValueError, UnicodeError, binascii.Error):
        decoded = value
    return _clean_email_text(decoded).strip()


def _gmail_headers(message: dict[str, Any]) -> dict[str, str]:
    headers: dict[str, str] = {}
    candidates = [message.get("headers")]
    payload = message.get("payload")
    if isinstance(payload, dict):
        candidates.append(payload.get("headers"))
    for collection in candidates:
        if isinstance(collection, dict):
            collection = [{"name": key, "value": value} for key, value in collection.items()]
        if not isinstance(collection, list):
            continue
        for header in collection:
            if not isinstance(header, dict):
                continue
            name = str(header.get("name") or header.get("key") or "").strip().casefold()
            value = header.get("value") or header.get("val")
            if name and value is not None:
                headers[name] = str(value).strip()
    return headers


def _gmail_message_text(message: dict[str, Any]) -> str:
    parts: list[str] = []

    def visit(part: Any) -> None:
        if not isinstance(part, dict):
            return
        mime = str(part.get("mimeType") or part.get("mime_type") or "").casefold()
        body = part.get("body")
        if isinstance(body, dict) and body.get("data") and (
            mime.startswith("text/") or not mime
        ):
            text = _decode_gmail_body(body.get("data"))
            if text:
                parts.append(text)
        for child in part.get("parts") or []:
            visit(child)

    payload = message.get("payload")
    if isinstance(payload, dict):
        visit(payload)
    for key in ("body", "text", "body_text", "snippet"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(_clean_email_text(value.strip()))
    # Prefer the decoded body; snippet is only a fallback, not an extra duplicate.
    return next((item for item in parts if item), "")


def _normalize_gmail_result(value: Any) -> Any:
    """Normalize Gmail API/Composio payloads into compact, readable messages."""
    if isinstance(value, list):
        return [_normalize_gmail_result(item) for item in value]
    if not isinstance(value, dict):
        return value

    normalized = {key: _normalize_gmail_result(item) for key, item in value.items()}
    if any(key in value for key in ("payload", "headers", "message_id")) and (
        value.get("id") or value.get("message_id")
    ):
        headers = _gmail_headers(value)
        message = {
            "id": value.get("id") or value.get("message_id"),
            "thread_id": value.get("threadId") or value.get("thread_id"),
            "from": headers.get("from") or value.get("from") or value.get("sender"),
            "to": headers.get("to") or value.get("to"),
            "subject": headers.get("subject") or value.get("subject"),
            "date": headers.get("date") or value.get("date") or value.get("internalDate"),
            "snippet": value.get("snippet"),
            "body": _gmail_message_text(value),
            "labels": value.get("labelIds") or value.get("labels") or [],
        }
        normalized["message"] = {k: v for k, v in message.items() if v not in (None, "", [])}
    message_collections = []
    for key in ("messages", "emails", "results", "data"):
        candidate = value.get(key)
        if isinstance(candidate, list):
            message_collections.append((key, candidate))
        elif isinstance(candidate, dict) and key == "data":
            for nested_key in ("messages", "emails", "results"):
                nested = candidate.get(nested_key)
                if isinstance(nested, list):
                    message_collections.append((nested_key, nested))

    for key, collection in message_collections:
        normalized_items = []
        for item in collection:
            if not isinstance(item, dict):
                normalized_items.append(_normalize_gmail_result(item))
                continue
            headers = _gmail_headers(item)
            readable = {
                "id": item.get("id") or item.get("message_id"),
                "thread_id": item.get("threadId") or item.get("thread_id"),
                "from": headers.get("from") or item.get("from") or item.get("sender"),
                "to": headers.get("to") or item.get("to"),
                "subject": headers.get("subject") or item.get("subject"),
                "date": headers.get("date") or item.get("date") or item.get("internalDate"),
                "snippet": item.get("snippet"),
                "body": _gmail_message_text(item),
                "labels": item.get("labelIds") or item.get("labels") or [],
            }
            normalized_items.append({k: v for k, v in readable.items() if v not in (None, "", [])})
        normalized[key] = normalized_items
    return normalized


def _extract_gmail_message_records(value: Any) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if isinstance(value, list):
        for item in value:
            records.extend(_extract_gmail_message_records(item))
    elif isinstance(value, dict):
        if (value.get("id") or value.get("message_id")) and any(
            key in value for key in ("payload", "headers", "snippet", "body", "message_id")
        ):
            records.append(value)
        for key, item in value.items():
            if key in {"messages", "emails", "results", "data", "items"}:
                records.extend(_extract_gmail_message_records(item))
    return records


def _gmail_detail_arguments(tool: Any, message_id: str) -> dict[str, Any] | None:
    schema = getattr(tool, "args_schema", None)
    try:
        schema_data = schema.model_json_schema() if hasattr(schema, "model_json_schema") else schema.schema() if hasattr(schema, "schema") else schema
    except Exception:
        schema_data = {}
    properties = schema_data.get("properties", {}) if isinstance(schema_data, dict) else {}
    for field in ("message_id", "id", "email_id", "messageId"):
        if field in properties:
            return {field: message_id}
    return None


def _requested_gmail_count(query: str) -> int | None:
    match = re.search(
        r"\b(?:fetch|get|show|list|find)\s+(?:my\s+)?(?:the\s+)?(\d{1,2})\s+(?:most\s+)?(?:recent|latest)?\s*(?:emails?|messages?)\b",
        query,
        re.IGNORECASE,
    )
    if not match:
        return None
    return max(1, min(int(match.group(1)), 25))


def _apply_gmail_count_from_schema(
    tool_name: str, arguments: dict[str, Any], tool: Any, query: str
) -> dict[str, Any]:
    if tool_name.upper() not in {"GMAIL_FETCH_EMAILS", "GMAIL_LIST_MESSAGES", "GMAIL_SEARCH_EMAILS"}:
        return arguments
    requested = _requested_gmail_count(query)
    if requested is None:
        return arguments
    schema = getattr(tool, "args_schema", None)
    try:
        schema_data = schema.model_json_schema() if hasattr(schema, "model_json_schema") else schema.schema() if hasattr(schema, "schema") else schema
    except Exception:
        schema_data = {}
    properties = schema_data.get("properties", {}) if isinstance(schema_data, dict) else {}
    for field in ("max_results", "maxResults", "limit", "page_size", "pageSize"):
        if field in properties:
            arguments[field] = requested
            break
    return arguments


