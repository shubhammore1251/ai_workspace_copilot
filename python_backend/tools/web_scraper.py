"""Bounded public-page fetcher. Redirects and private-network targets are rejected."""

from html.parser import HTMLParser
import ipaddress
import socket
from urllib.parse import urlsplit

import httpx

MAX_RESPONSE_BYTES = 1_000_000
MAX_TEXT_CHARS = 12_000
TIMEOUT_SECONDS = 8.0


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg", "iframe", "form"}:
            self._skip_depth += 1
        if tag.lower() == "title":
            self._in_title = True
        if tag.lower() in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "section"}:
            self.parts.append("\\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg", "iframe", "form"} and self._skip_depth:
            self._skip_depth -= 1
        if tag.lower() == "title":
            self._in_title = False
        if tag.lower() in {"p", "div", "li", "tr", "h1", "h2", "h3", "section"}:
            self.parts.append("\\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        text = data.strip()
        if not text:
            return
        if self._in_title:
            self.title_parts.append(text)
        self.parts.append(text + " ")


def _validate_public_url(url: str) -> str:
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are supported.")
        if not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("The URL is invalid or contains credentials.")
        expected_port = 443 if parsed.scheme == "https" else 80
        if parsed.port is not None and parsed.port != expected_port:
            raise ValueError("Only the default port for the URL scheme is allowed.")
        if len(url) > 2048:
            raise ValueError("The URL is too long.")
        host = parsed.hostname.rstrip(".").lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
            raise ValueError("Private and local network URLs are not allowed.")
        addresses = {entry[4][0] for entry in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)}
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("Private and non-public network targets are not allowed.")
        return parsed.geturl()
    except (socket.gaierror, UnicodeError) as exc:
        raise ValueError("The URL hostname could not be resolved safely.") from exc


def scrape_public_page(url: str) -> dict[str, str]:
    """Fetch one public HTTP(S) page without following redirects or loading subresources."""
    safe_url = _validate_public_url(url)
    chunks: list[bytes] = []
    total = 0
    with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=False, trust_env=False, headers={"User-Agent": "AIWorkspaceCopilot/1.0 (public-page reader)"}) as client:
        with client.stream("GET", safe_url) as response:
            if response.status_code in {301, 302, 303, 307, 308}:
                raise ValueError("Redirects are not followed for security reasons.")
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if not any(kind in content_type for kind in ("text/html", "text/plain", "application/xhtml+xml")):
                raise ValueError("Only HTML and plain-text pages can be read.")
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_RESPONSE_BYTES:
                    raise ValueError("The page exceeds the 1 MB read limit.")
                chunks.append(chunk)
    raw = b"".join(chunks)
    encoding = "utf-8"
    try:
        text = raw.decode(encoding, errors="replace")
    except LookupError:
        text = raw.decode("utf-8", errors="replace")
    if "html" in content_type or "xhtml" in content_type:
        parser = _TextExtractor()
        parser.feed(text)
        title = " ".join(parser.title_parts)[:300]
        body = " ".join(" ".join(parser.parts).split())[:MAX_TEXT_CHARS]
    else:
        title = safe_url
        body = " ".join(text.split())[:MAX_TEXT_CHARS]
    if not body:
        raise ValueError("No readable page text was found.")
    return {"url": safe_url, "title": title or safe_url, "content": body}
