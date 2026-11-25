"""HTTP helpers that pin outbound connections to validated public IP addresses.

DNS is resolved exactly once per request. The TCP socket connects to one of those
validated addresses while HTTP Host and TLS SNI/certificate verification retain
the original hostname. Redirects are deliberately never followed.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class SafeResponse:
    status: int
    headers: dict[str, str]
    body: bytes

def resolve_public_addresses(host: str, port: int) -> tuple[str, ...]:
    normalized = host.rstrip(".").lower()
    if (
        not normalized
        or normalized in {"localhost", "localhost.localdomain"}
        or normalized.endswith(
            (".localhost", ".local", ".internal", ".test", ".invalid")
        )
    ):
        raise ValueError("Private and local network destinations are not allowed.")
    try:
        literal = ipaddress.ip_address(normalized)
        addresses = {str(literal)}
    except ValueError:
        try:
            records = socket.getaddrinfo(normalized, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError("The URL hostname could not be resolved safely.") from exc
        addresses = {record[4][0].split("%", 1)[0] for record in records}
    if not addresses:
        raise ValueError("The URL hostname did not resolve to an IP address.")
    parsed = [ipaddress.ip_address(item) for item in addresses]
    if any(not address.is_global for address in parsed):
        raise ValueError("Private and non-public network destinations are not allowed.")
    # Deterministic order; IPv4 first tends to be more broadly reachable.
    return tuple(
        sorted(
            addresses, key=lambda value: (ipaddress.ip_address(value).version, value)
        )
    )


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, pinned_ip: str, timeout: float):
        super().__init__(host, port=port, timeout=timeout)
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._pinned_ip, self.port), self.timeout, self.source_address
        )


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, pinned_ip: str, timeout: float):
        super().__init__(
            host, port=port, timeout=timeout, context=ssl.create_default_context()
        )
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        raw = socket.create_connection(
            (self._pinned_ip, self.port), self.timeout, self.source_address
        )
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def safe_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 8.0,
    max_response_bytes: int = 1_000_000,
) -> SafeResponse:
    """Make one direct request to a validated public IP; no proxy or redirects."""
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("The URL is invalid or too long.")
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid HTTP and HTTPS URLs are supported.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing credentials are not allowed.")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port != (443 if parsed.scheme == "https" else 80):
        raise ValueError("Only the default HTTP/HTTPS ports are allowed.")
    host = parsed.hostname.encode("idna").decode("ascii").rstrip(".")
    addresses = resolve_public_addresses(host, port)
    target = parsed.path or "/"
    if parsed.query:
        target += "?" + parsed.query
    connection_errors: list[Exception] = []
    for pinned_ip in addresses:
        connection: http.client.HTTPConnection
        if parsed.scheme == "https":
            connection = _PinnedHTTPSConnection(host, port, pinned_ip, timeout)
        else:
            connection = _PinnedHTTPConnection(host, port, pinned_ip, timeout)
        try:
            host_header = f"[{host}]" if ":" in host else host
            request_headers = {
                "Host": host_header,
                "Connection": "close",
                "User-Agent": "AIWorkspaceCopilot/1.0",
            }
            request_headers.update(headers or {})
            connection.request(
                method.upper(), target, body=body, headers=request_headers
            )
            response = connection.getresponse()
            chunks: list[bytes] = []
            remaining = max_response_bytes + 1
            while remaining > 0:
                chunk = response.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            content = b"".join(chunks)
            if len(content) > max_response_bytes:
                raise ValueError(
                    f"The response exceeds the {max_response_bytes}-byte limit."
                )
            return SafeResponse(
                status=response.status,
                headers={key.lower(): value for key, value in response.getheaders()},
                body=content,
            )
        except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
            connection_errors.append(exc)
        finally:
            connection.close()
    raise OSError("Could not connect to any validated public address.") from (
        connection_errors[-1] if connection_errors else None
    )


def safe_json_post(
    url: str, payload: dict, *, headers: dict[str, str], timeout: float = 10.0
) -> SafeResponse:
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        **headers,
    }
    return safe_request(
        "POST",
        url,
        headers=request_headers,
        body=body,
        timeout=timeout,
        max_response_bytes=64 * 1024,
    )
