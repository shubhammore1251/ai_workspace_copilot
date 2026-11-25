from __future__ import annotations

import socket
from unittest.mock import Mock, patch

import pytest

from app.services.safe_http import resolve_public_addresses, safe_request


def test_resolver_rejects_private_dns_answers():
    with patch("app.services.safe_http.socket.getaddrinfo") as getaddrinfo:
        getaddrinfo.return_value = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
        with pytest.raises(ValueError, match="Private and non-public"):
            resolve_public_addresses("attacker.example", 443)


def test_resolver_returns_only_validated_public_addresses():
    with patch("app.services.safe_http.socket.getaddrinfo") as getaddrinfo:
        getaddrinfo.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        ]
        assert resolve_public_addresses("example.com", 443) == ("93.184.216.34",)


def test_request_connects_to_pinned_ip_not_hostname():
    fake_response = Mock(status=200)
    fake_response.getheaders.return_value = [("Content-Type", "text/plain")]
    fake_response.read.side_effect = [b"ok", b""]
    with (
        patch("app.services.safe_http.resolve_public_addresses", return_value=("93.184.216.34",)),
        patch("app.services.safe_http._PinnedHTTPSConnection") as connection_class,
    ):
        connection = connection_class.return_value
        connection.getresponse.return_value = fake_response
        result = safe_request("GET", "https://example.com/path", max_response_bytes=100)
    connection_class.assert_called_once_with("example.com", 443, "93.184.216.34", 8.0)
    connection.request.assert_called_once()
    assert result.status == 200
    assert result.body == b"ok"


def test_request_rejects_redirect_response_without_following_it():
    fake_response = Mock(status=302)
    fake_response.getheaders.return_value = [("Location", "http://127.0.0.1/")]
    fake_response.read.side_effect = [b"", b""]
    with (
        patch("app.services.safe_http.resolve_public_addresses", return_value=("93.184.216.34",)),
        patch("app.services.safe_http._PinnedHTTPSConnection") as connection_class,
    ):
        connection_class.return_value.getresponse.return_value = fake_response
        result = safe_request("GET", "https://example.com/", max_response_bytes=100)
    assert result.status == 302
    assert connection_class.return_value.request.call_count == 1


def test_request_enforces_response_size_limit():
    fake_response = Mock(status=200)
    fake_response.getheaders.return_value = []
    fake_response.read.side_effect = [b"12345", b""]
    with (
        patch("app.services.safe_http.resolve_public_addresses", return_value=("93.184.216.34",)),
        patch("app.services.safe_http._PinnedHTTPSConnection") as connection_class,
    ):
        connection_class.return_value.getresponse.return_value = fake_response
        with pytest.raises(ValueError, match="response exceeds"):
            safe_request("GET", "https://example.com/", max_response_bytes=4)
