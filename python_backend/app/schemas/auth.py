import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    workspace_name: str = Field(min_length=2, max_length=120)

    @field_validator("full_name", "workspace_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not 2 <= len(value) <= 120:
            raise ValueError("Must contain between 2 and 120 characters")
        if re.search(r"<\s*/?\s*[a-z!][^>]*>", value, flags=re.IGNORECASE):
            raise ValueError("HTML markup is not allowed")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class OtpRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    route_token: str = Field(min_length=20, max_length=2048)


class RouteTokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=2048)


class RouteTokenResponse(BaseModel):
    valid: bool
    email: EmailStr
    purpose: str


class FlowStartResponse(BaseModel):
    message: str
    route_token: str


class VerifyResetOtpRequest(OtpRequest):
    pass


class ResetPasswordRequest(BaseModel):
    route_token: str = Field(min_length=20, max_length=2048)
    new_password: str = Field(min_length=12, max_length=128)


class EmailRequest(BaseModel):
    email: EmailStr


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    full_name: str
    email: EmailStr
    is_active: bool
    is_email_verified: bool
    onboarding_status: str = "completed"
    role: str = "user"
    admin_mfa_enabled: bool = False
    created_at: datetime


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    created_at: datetime


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    absolute_expires_at: datetime
    user_agent: str | None = None


class CurrentSessionResponse(BaseModel):
    user: UserResponse
    session: SessionResponse
    workspace: WorkspaceResponse | None = None


class AuthResponse(BaseModel):
    user: UserResponse
    csrf_token: str


class MessageResponse(BaseModel):
    message: str


class CSRFTokenResponse(BaseModel):
    csrf_token: str
