"""Bounded public-page reader using BeautifulSoup and strict URL checks."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

import httpx
from bs4 import BeautifulSoup

MAX_RESPONSE_BYTES = 1_000_000
MAX_TEXT_CHARS = 12_000
TIMEOUT_SECONDS = 8.0


def _validate_public_url(url: str) -> str:
    """Validate an HTTP(S) URL and reject non-public DNS destinations."""
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("The URL is invalid or too long.")
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are supported.")
        if not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("The URL is invalid or contains credentials.")
        port = parsed.port
        expected_port = 443 if parsed.scheme == "https" else 80
        if port is not None and port != expected_port:
            raise ValueError("Only the default port for the URL scheme is allowed.")
        host = parsed.hostname.rstrip(".").lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal", ".localhost")):
            raise ValueError("Private and local network URLs are not allowed.")
        try:
            literal = ipaddress.ip_address(host)
            addresses = {str(literal)}
        except ValueError:
            addresses = {
                entry[4][0]
                for entry in socket.getaddrinfo(
                    host, port or expected_port, type=socket.SOCK_STREAM
                )
            }
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("Private and non-public network targets are not allowed.")
        return parsed.geturl()
    except (socket.gaierror, UnicodeError, OSError) as exc:
        raise ValueError("The URL hostname could not be resolved safely.") from exc


def scrape_public_page(url: str) -> dict[str, str]:
    """Fetch a single public page; do not follow redirects or load subresources."""
    safe_url = _validate_public_url(url)
    chunks: list[bytes] = []
    total = 0
    content_type = ""
    with httpx.Client(
        timeout=TIMEOUT_SECONDS,
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "AIWorkspaceCopilot/1.0 (public-page reader)"},
    ) as client:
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
    text = raw.decode("utf-8", errors="replace")
    if "html" in content_type or "xhtml" in content_type:
        soup = BeautifulSoup(text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else safe_url
        for node in soup(["script", "style", "noscript", "svg", "iframe", "form", "nav", "footer", "header"]):
            node.decompose()
        body_node = soup.find("main") or soup.find("article") or soup.body or soup
        body = body_node.get_text("\n", strip=True)
    else:
        title = safe_url
        body = text
    body = " ".join(body.split())[:MAX_TEXT_CHARS]
    if not body:
        raise ValueError("No readable page text was found.")
    return {"url": safe_url, "title": title[:300] or safe_url, "content": body}


def fetch_public_document(url: str) -> dict[str, str | bytes]:
    """Fetch a supported public document URL without following redirects."""
    from urllib.parse import unquote, urlsplit

    safe_url = _validate_public_url(url)
    chunks: list[bytes] = []
    total = 0
    with httpx.Client(
        timeout=20.0,
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "AIWorkspaceCopilot/1.0 (document ingestion)"},
    ) as client:
        with client.stream("GET", safe_url) as response:
            if response.status_code in {301, 302, 303, 307, 308}:
                raise ValueError("Redirects are not followed for security reasons.")
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            extension_by_type = {
                "application/pdf": ".pdf",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
                "text/csv": ".csv",
                "text/plain": ".txt",
            }
            extension = extension_by_type.get(content_type)
            if extension is None:
                raise ValueError("URL is not a supported document. Use a PDF, DOCX, XLSX, CSV, or plain-text URL.")
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > 20 * 1024 * 1024:
                    raise ValueError("The document exceeds the 20 MB URL-ingestion limit.")
                chunks.append(chunk)
            disposition = response.headers.get("content-disposition", "")
            filename = ""
            if "filename=" in disposition:
                filename = disposition.split("filename=", 1)[1].strip().strip('"; ')
            if not filename:
                filename = unquote(urlsplit(safe_url).path.rsplit("/", 1)[-1])
            if not filename or not filename.lower().endswith(extension):
                filename = f"downloaded-document{extension}"
    return {
        "url": safe_url,
        "filename": filename[:255],
        "extension": extension,
        "content_type": content_type,
        "content": b"".join(chunks),
    }
