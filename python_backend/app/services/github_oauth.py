import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.core.config import settings

GITHUB_API = "https://api.github.com"
GITHUB_OAUTH = "https://github.com/login/oauth"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def token_cipher() -> Fernet:
    key = settings.github_token_encryption_key.strip()
    if not key:
        raise HTTPException(status_code=503, detail="GitHub token encryption is not configured")
    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError):
        raise HTTPException(status_code=503, detail="GitHub token encryption key is invalid")


def encrypt_token(token: str) -> str:
    return token_cipher().encrypt(token.encode("utf-8")).decode("utf-8")


def decrypt_token(token: str) -> str:
    try:
        return token_cipher().decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=503, detail="Stored GitHub credentials cannot be decrypted; reconnect GitHub")


def new_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier, challenge


def build_install_url(state: str) -> str:
    slug = settings.github_app_slug.strip()
    if not slug:
        raise HTTPException(status_code=503, detail="GitHub App slug is not configured")
    return f"https://github.com/apps/{slug}/installations/new?{urlencode({'state': state})}"


def build_authorization_url(state: str, verifier: str) -> str:
    client_id = settings.github_app_client_id.strip()
    redirect_uri = settings.github_oauth_callback_url.strip()
    if not client_id or not redirect_uri:
        raise HTTPException(status_code=503, detail="GitHub App OAuth settings are not configured")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "state": state,
        "scope": "offline_access",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"{GITHUB_OAUTH}/authorize?{urlencode(params)}"


def exchange_code(code: str, verifier: str) -> dict:
    if not settings.github_app_client_id or not settings.github_app_client_secret or not settings.github_oauth_callback_url:
        raise HTTPException(status_code=503, detail="GitHub App OAuth settings are not configured")
    try:
        response = httpx.post(
            f"{GITHUB_OAUTH}/access_token",
            data={
                "client_id": settings.github_app_client_id,
                "client_secret": settings.github_app_client_secret,
                "code": code,
                "redirect_uri": settings.github_oauth_callback_url,
                "code_verifier": verifier,
            },
            headers={"Accept": "application/json"},
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=502, detail="GitHub token exchange failed")
    if payload.get("error") or not payload.get("access_token"):
        raise HTTPException(status_code=502, detail="GitHub did not return an access token")
    if not payload.get("refresh_token") or not payload.get("expires_in") or not payload.get("refresh_token_expires_in"):
        raise HTTPException(status_code=502, detail="GitHub did not return expiring tokens; verify offline_access and token expiration settings")
    return payload


def refresh_token_pair(db, connection) -> str:
    """Return a usable access token, rotating and persisting both tokens when needed."""
    now = utcnow()
    if connection.status != "connected":
        raise HTTPException(status_code=409, detail="GitHub must be reconnected")
    if connection.access_token_expires_at > now + timedelta(minutes=5):
        return decrypt_token(connection.access_token_encrypted)
    if connection.refresh_token_expires_at <= now:
        connection.status = "reauthorization_required"
        db.commit()
        raise HTTPException(status_code=409, detail="GitHub session expired; reconnect your GitHub account")

    refresh_token = decrypt_token(connection.refresh_token_encrypted)
    try:
        response = httpx.post(
            f"{GITHUB_OAUTH}/access_token",
            data={
                "client_id": settings.github_app_client_id,
                "client_secret": settings.github_app_client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
            headers={"Accept": "application/json"},
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        connection.status = "reauthorization_required"
        db.commit()
        raise HTTPException(status_code=409, detail="Unable to refresh GitHub credentials; reconnect your GitHub account")

    if payload.get("error") or not payload.get("access_token") or not payload.get("refresh_token"):
        connection.status = "reauthorization_required"
        db.commit()
        raise HTTPException(status_code=409, detail="GitHub refresh token is invalid or expired; reconnect your account")

    connection.access_token_encrypted = encrypt_token(payload["access_token"])
    connection.refresh_token_encrypted = encrypt_token(payload["refresh_token"])
    connection.access_token_expires_at = now + timedelta(seconds=int(payload.get("expires_in", 28800)))
    connection.refresh_token_expires_at = now + timedelta(seconds=int(payload.get("refresh_token_expires_in", 15897600)))
    connection.updated_at = now
    db.commit()
    return payload["access_token"]


def github_api_get(url: str, access_token: str, params: dict | None = None) -> httpx.Response:
    try:
        response = httpx.get(
            url,
            params=params,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=20.0,
        )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Unable to reach GitHub API")
    if response.status_code == 401:
        raise HTTPException(status_code=409, detail="GitHub authorization is no longer valid; reconnect your account")
    if response.status_code == 429 or (response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0"):
        raise HTTPException(status_code=429, detail="GitHub API rate limit reached; retry later")
    if response.status_code == 403:
        raise HTTPException(status_code=403, detail="GitHub denied access to this resource; check app installation and repository permissions")
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="GitHub resource not found or not accessible to this installation")
    if response.is_error:
        raise HTTPException(status_code=502, detail="GitHub API request failed")
    return response


def frontend_redirect(status_value: str) -> str:
    from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

    target = settings.github_frontend_success_url.strip()
    if not target:
        origins = [item.strip().rstrip("/") for item in settings.frontend_origins.split(",") if item.strip()]
        target = (origins[0] if origins else "http://localhost:3000") + "/settings/integrations"
    parts = urlsplit(target)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["github"] = status_value
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
