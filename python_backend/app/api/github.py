import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_csrf
from app.core.config import settings
from app.db.session import get_db
from app.models.github_connection import GitHubConnection, GitHubOAuthState, GitHubRepository
from app.models.user import User
from app.schemas.github import (
    GitHubConnectStartResponse,
    GitHubConnectionResponse,
    GitHubRepositoryListResponse,
    GitHubRepositorySelectionRequest,
    GitHubRepositorySelectionResponse,
)
from app.services.github_oauth import (
    build_authorization_url,
    build_install_url,
    encrypt_token,
    exchange_code,
    frontend_redirect,
    github_api_get,
    refresh_token_pair,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/github", tags=["GitHub"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def _state_hash(raw_state: str) -> str:
    return hashlib.sha256(raw_state.encode("utf-8")).hexdigest()


def _load_valid_state(db: Session, raw_state: str) -> GitHubOAuthState:
    if not raw_state:
        raise HTTPException(status_code=400, detail="Missing OAuth state")
    state = db.scalar(select(GitHubOAuthState).where(GitHubOAuthState.state_hash == _state_hash(raw_state)))
    if state is None:
        raise HTTPException(status_code=400, detail="Invalid or already-used GitHub OAuth state")
    expires_at = state.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        db.delete(state)
        db.commit()
        raise HTTPException(status_code=400, detail="GitHub OAuth state expired; start the connection again")
    return state


def _parse_github_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


@router.post(
    "/connect",
    response_model=GitHubConnectStartResponse,
    dependencies=[Depends(require_csrf)],
)
def start_github_connection(user: CurrentUser, db: DbSession) -> GitHubConnectStartResponse:
    """Start GitHub App installation. GitHub then redirects through setup and user authorization."""
    if not all((settings.github_app_slug, settings.github_app_client_id, settings.github_app_client_secret, settings.github_oauth_callback_url, settings.github_setup_callback_url)):
        raise HTTPException(status_code=503, detail="GitHub App settings are not configured")
    from app.services.github_oauth import token_cipher
    token_cipher()  # Fail before redirecting if the encryption key is missing or invalid.

    now = datetime.now(timezone.utc)
    db.execute(delete(GitHubOAuthState).where(GitHubOAuthState.user_id == user.id, GitHubOAuthState.expires_at <= now))
    raw_state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)[:96]
    state = GitHubOAuthState(
        state_hash=_state_hash(raw_state),
        user_id=user.id,
        code_verifier=verifier,
        expires_at=now + timedelta(minutes=10),
    )
    db.add(state)
    db.commit()
    return GitHubConnectStartResponse(
        installation_url=build_install_url(raw_state),
        expires_at=state.expires_at,
    )


@router.get("/setup")
def github_app_setup_callback(
    db: DbSession,
    state: str = Query(default=""),
    installation_id: str | None = Query(default=None),
    setup_action: str | None = Query(default=None),
):
    """GitHub App setup callback; continue into the user authorization flow."""
    try:
        oauth_state = _load_valid_state(db, state)
        if setup_action not in {"install", "update"} or not installation_id or not installation_id.isdigit():
            raise HTTPException(status_code=400, detail="GitHub App installation was not completed")
        oauth_state.installation_id = installation_id
        db.commit()
        return RedirectResponse(build_authorization_url(state, oauth_state.code_verifier), status_code=302)
    except HTTPException:
        return RedirectResponse(frontend_redirect("error"), status_code=302)


@router.get("/oauth/callback")
def github_oauth_callback(
    db: DbSession,
    code: str | None = Query(default=None),
    state: str = Query(default=""),
    error: str | None = Query(default=None),
):
    """Exchange the GitHub authorization code and store encrypted rotating tokens."""
    if error or not code:
        return RedirectResponse(frontend_redirect("denied" if error else "error"), status_code=302)
    try:
        oauth_state = _load_valid_state(db, state)
        if not oauth_state.installation_id:
            raise HTTPException(status_code=400, detail="GitHub App must be installed before authorization")
        token_payload = exchange_code(code, oauth_state.code_verifier)
        access_token = token_payload["access_token"]
        profile_response = github_api_get("https://api.github.com/user", access_token)
        profile = profile_response.json()
        if not profile.get("id") or not profile.get("login"):
            raise HTTPException(status_code=502, detail="GitHub did not return a valid user profile")

        connection = db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == oauth_state.user_id))
        now = datetime.now(timezone.utc)
        installation_changed = bool(connection and connection.installation_id != oauth_state.installation_id)
        if connection is None:
            connection = GitHubConnection(
                user_id=oauth_state.user_id,
                github_user_id=int(profile["id"]),
                github_login=profile["login"],
                installation_id=oauth_state.installation_id,
                access_token_encrypted=encrypt_token(access_token),
                refresh_token_encrypted=encrypt_token(token_payload["refresh_token"]),
                access_token_expires_at=now + timedelta(seconds=int(token_payload["expires_in"])),
                refresh_token_expires_at=now + timedelta(seconds=int(token_payload["refresh_token_expires_in"])),
                status="connected",
                scopes=token_payload.get("scope", "offline_access") or "offline_access",
            )
            db.add(connection)
        else:
            if installation_changed:
                db.execute(delete(GitHubRepository).where(GitHubRepository.connection_id == connection.id))
            connection.github_user_id = int(profile["id"])
            connection.github_login = profile["login"]
            connection.installation_id = oauth_state.installation_id
            connection.access_token_encrypted = encrypt_token(access_token)
            connection.refresh_token_encrypted = encrypt_token(token_payload["refresh_token"])
            connection.access_token_expires_at = now + timedelta(seconds=int(token_payload["expires_in"]))
            connection.refresh_token_expires_at = now + timedelta(seconds=int(token_payload["refresh_token_expires_in"]))
            connection.status = "connected"
            connection.scopes = token_payload.get("scope", "offline_access") or "offline_access"
        db.delete(oauth_state)
        db.commit()
        return RedirectResponse(frontend_redirect("connected"), status_code=302)
    except HTTPException as exc:
        db.rollback()
        logger.warning("GitHub OAuth callback failed: %s", exc.detail)
        return RedirectResponse(frontend_redirect("error"), status_code=302)
    except Exception:
        db.rollback()
        logger.exception("Unexpected GitHub OAuth callback error")
        return RedirectResponse(frontend_redirect("error"), status_code=302)


@router.get("/connection", response_model=GitHubConnectionResponse)
def get_github_connection(user: CurrentUser, db: DbSession) -> GitHubConnectionResponse:
    connection = db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == user.id))
    if connection is None:
        return GitHubConnectionResponse(connected=False)
    return GitHubConnectionResponse(
        connected=connection.status == "connected",
        github_login=connection.github_login,
        installation_id=connection.installation_id,
        status=connection.status,
        access_token_expires_at=connection.access_token_expires_at,
        refresh_token_expires_at=connection.refresh_token_expires_at,
    )


@router.get("/repositories", response_model=GitHubRepositoryListResponse)
def list_github_repositories(user: CurrentUser, db: DbSession) -> GitHubRepositoryListResponse:
    connection = db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == user.id))
    if connection is None:
        raise HTTPException(status_code=404, detail="Connect GitHub before listing repositories")
    saved = db.scalars(select(GitHubRepository).where(GitHubRepository.connection_id == connection.id).order_by(GitHubRepository.full_name.asc())).all()
    return GitHubRepositoryListResponse(repositories=saved, total=len(saved))


@router.post(
    "/repositories/sync",
    response_model=GitHubRepositoryListResponse,
    dependencies=[Depends(require_csrf)],
)
def sync_github_repositories(user: CurrentUser, db: DbSession) -> GitHubRepositoryListResponse:
    connection = db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == user.id))
    if connection is None:
        raise HTTPException(status_code=404, detail="Connect GitHub before syncing repositories")

    access_token = refresh_token_pair(db, connection)
    # Persist rotated tokens before making subsequent GitHub API requests.
    db.commit()
    repositories: list[dict] = []
    page = 1
    while True:
        response = github_api_get(
            f"https://api.github.com/user/installations/{connection.installation_id}/repositories",
            access_token,
            params={"per_page": 100, "page": page},
        )
        payload = response.json()
        page_items = payload.get("repositories", [])
        if not isinstance(page_items, list):
            raise HTTPException(status_code=502, detail="GitHub returned an invalid repository list")
        repositories.extend(page_items)
        if len(page_items) < 100:
            break
        page += 1
        if page > 100:
            raise HTTPException(status_code=502, detail="GitHub returned too many repository pages")

    now = datetime.now(timezone.utc)
    returned_ids: set[int] = set()
    for item in repositories:
        repo_id = item.get("id")
        owner = item.get("owner") or {}
        if not isinstance(repo_id, int) or not owner.get("login") or not item.get("name"):
            continue
        returned_ids.add(repo_id)
        repo = db.scalar(select(GitHubRepository).where(
            GitHubRepository.connection_id == connection.id,
            GitHubRepository.github_repo_id == repo_id,
        ))
        if repo is None:
            repo = GitHubRepository(connection_id=connection.id, github_repo_id=repo_id,
                owner_login=owner["login"], name=item["name"], full_name=item.get("full_name", f"{owner['login']}/{item['name']}"),
                html_url=item.get("html_url", ""), private=bool(item.get("private", False)),
                default_branch=item.get("default_branch") or "main", selected=False)
            db.add(repo)
        repo.owner_login = owner["login"]
        repo.name = item["name"]
        repo.full_name = item.get("full_name", f"{owner['login']}/{item['name']}")
        repo.description = item.get("description")
        repo.html_url = item.get("html_url", "")
        repo.private = bool(item.get("private", False))
        repo.default_branch = item.get("default_branch") or "main"
        repo.language = item.get("language")
        repo.archived = bool(item.get("archived", False))
        repo.pushed_at = _parse_github_datetime(item.get("pushed_at"))
        repo.permissions = item.get("permissions") if isinstance(item.get("permissions"), dict) else None
        repo.last_synced_at = now

    # Remove stale cached repositories so a repository removed from the app installation
    # cannot remain selectable in the workspace.
    existing_repos = db.scalars(select(GitHubRepository).where(GitHubRepository.connection_id == connection.id)).all()
    for repo in existing_repos:
        if repo.github_repo_id not in returned_ids:
            db.delete(repo)
    db.commit()
    saved = db.scalars(select(GitHubRepository).where(GitHubRepository.connection_id == connection.id).order_by(GitHubRepository.full_name.asc())).all()
    return GitHubRepositoryListResponse(repositories=saved, total=len(saved))


@router.patch(
    "/repositories/{github_repo_id}/selection",
    response_model=GitHubRepositorySelectionResponse,
    dependencies=[Depends(require_csrf)],
)
def set_repository_selection(
    github_repo_id: int,
    payload: GitHubRepositorySelectionRequest,
    user: CurrentUser,
    db: DbSession,
) -> GitHubRepositorySelectionResponse:
    repo = db.scalar(
        select(GitHubRepository)
        .join(GitHubConnection, GitHubRepository.connection_id == GitHubConnection.id)
        .where(GitHubConnection.user_id == user.id, GitHubRepository.github_repo_id == github_repo_id)
    )
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not found; refresh the GitHub repository list")
    repo.selected = payload.selected
    db.commit()
    db.refresh(repo)
    return GitHubRepositorySelectionResponse(
        id=repo.id,
        github_repo_id=repo.github_repo_id,
        full_name=repo.full_name,
        selected=repo.selected,
    )


@router.delete("/connection", dependencies=[Depends(require_csrf)])
def disconnect_github(user: CurrentUser, db: DbSession) -> dict[str, str]:
    connection = db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == user.id))
    if connection is not None:
        db.delete(connection)
        db.commit()
    return {"status": "disconnected"}
