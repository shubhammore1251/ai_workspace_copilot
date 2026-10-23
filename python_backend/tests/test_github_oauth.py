from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException

from app.core.config import settings
from app.services import github_oauth


class FakeDB:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


class FakeConnection:
    def __init__(self):
        self.status = "connected"
        self.access_token_encrypted = github_oauth.encrypt_token("old-access")
        self.refresh_token_encrypted = github_oauth.encrypt_token("old-refresh")
        self.access_token_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.refresh_token_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        self.updated_at = None


def test_token_encryption_round_trip(monkeypatch):
    monkeypatch.setattr(settings, "github_token_encryption_key", Fernet.generate_key().decode())
    token = "ghu_example_secret_token"
    encrypted = github_oauth.encrypt_token(token)
    assert encrypted != token
    assert github_oauth.decrypt_token(encrypted) == token


def test_authorization_url_requests_offline_access_and_pkce(monkeypatch):
    monkeypatch.setattr(settings, "github_app_client_id", "Iv1.test-client")
    monkeypatch.setattr(settings, "github_oauth_callback_url", "https://api.example.test/api/v1/github/oauth/callback")
    url = github_oauth.build_authorization_url("state-123", "verifier-123")
    query = parse_qs(urlparse(url).query)
    assert query["scope"] == ["offline_access"]
    assert query["state"] == ["state-123"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"][0] != "verifier-123"


def test_refresh_rotates_and_persists_both_tokens(monkeypatch):
    monkeypatch.setattr(settings, "github_token_encryption_key", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "github_app_client_id", "client-id")
    monkeypatch.setattr(settings, "github_app_client_secret", "client-secret")
    connection = FakeConnection()
    db = FakeDB()

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "access_token": "new-access",
                "refresh_token": "new-refresh",
                "expires_in": 28800,
                "refresh_token_expires_in": 15897600,
            }

    calls = []
    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(github_oauth.httpx, "post", fake_post)
    access = github_oauth.refresh_token_pair(db, connection)

    assert access == "new-access"
    assert github_oauth.decrypt_token(connection.access_token_encrypted) == "new-access"
    assert github_oauth.decrypt_token(connection.refresh_token_encrypted) == "new-refresh"
    assert connection.access_token_expires_at > datetime.now(timezone.utc)
    assert connection.refresh_token_expires_at > connection.access_token_expires_at
    assert db.commits == 1
    assert calls[0][1]["data"]["grant_type"] == "refresh_token"
    assert calls[0][1]["data"]["refresh_token"] == "old-refresh"


def test_expired_refresh_token_requires_reauthorization(monkeypatch):
    monkeypatch.setattr(settings, "github_token_encryption_key", Fernet.generate_key().decode())
    connection = FakeConnection()
    connection.refresh_token_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db = FakeDB()

    with pytest.raises(HTTPException) as exc:
        github_oauth.refresh_token_pair(db, connection)

    assert exc.value.status_code == 409
    assert connection.status == "reauthorization_required"
    assert db.commits == 1


def test_valid_access_token_does_not_refresh(monkeypatch):
    monkeypatch.setattr(settings, "github_token_encryption_key", Fernet.generate_key().decode())
    connection = FakeConnection()
    connection.access_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
    db = FakeDB()

    def unexpected_post(*args, **kwargs):
        raise AssertionError("refresh should not be called for a valid access token")

    monkeypatch.setattr(github_oauth.httpx, "post", unexpected_post)
    assert github_oauth.refresh_token_pair(db, connection) == "old-access"
    assert db.commits == 0


def test_failed_refresh_marks_connection_for_reauthorization(monkeypatch):
    import httpx

    monkeypatch.setattr(settings, "github_token_encryption_key", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "github_app_client_id", "client-id")
    monkeypatch.setattr(settings, "github_app_client_secret", "client-secret")
    connection = FakeConnection()
    db = FakeDB()

    def failed_post(*args, **kwargs):
        raise httpx.ConnectError("test failure")

    monkeypatch.setattr(github_oauth.httpx, "post", failed_post)
    with pytest.raises(HTTPException) as exc:
        github_oauth.refresh_token_pair(db, connection)

    assert exc.value.status_code == 409
    assert connection.status == "reauthorization_required"
    assert db.commits == 1
