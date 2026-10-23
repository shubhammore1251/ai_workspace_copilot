import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GitHubConnectStartResponse(BaseModel):
    installation_url: str
    expires_at: datetime


class GitHubConnectionResponse(BaseModel):
    connected: bool
    github_login: str | None = None
    installation_id: str | None = None
    status: str | None = None
    access_token_expires_at: datetime | None = None
    refresh_token_expires_at: datetime | None = None


class GitHubRepositoryResponse(BaseModel):
    id: uuid.UUID
    github_repo_id: int
    owner_login: str
    name: str
    full_name: str
    description: str | None
    html_url: str
    private: bool
    default_branch: str
    language: str | None
    archived: bool
    pushed_at: datetime | None
    selected: bool

    model_config = ConfigDict(from_attributes=True)


class GitHubRepositoryListResponse(BaseModel):
    repositories: list[GitHubRepositoryResponse]
    total: int


class GitHubRepositorySelectionRequest(BaseModel):
    selected: bool = Field(..., description="Whether this repository should be available to Engineering Intelligence")


class GitHubRepositorySelectionResponse(BaseModel):
    id: uuid.UUID
    github_repo_id: int
    full_name: str
    selected: bool

    model_config = ConfigDict(from_attributes=True)
