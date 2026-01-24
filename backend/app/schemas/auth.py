"""
Authentication schemas for login, tokens, and user context.
"""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.base import BaseSchema


class LoginRequest(BaseSchema):
    """Request schema for user login."""

    email: EmailStr
    password: str = Field(..., min_length=1)
    remember_me: bool = False


class TokenPayload(BaseSchema):
    """JWT token payload."""

    sub: UUID  # User ID
    tenant_id: UUID
    email: str
    role: str
    type: str  # "access" or "refresh"
    exp: datetime
    iat: datetime | None = None


class TokenResponse(BaseSchema):
    """Response schema for token generation."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # Seconds until access token expires


class RefreshTokenRequest(BaseSchema):
    """Request schema for token refresh."""

    refresh_token: str


class CurrentUser(BaseSchema):
    """Current authenticated user context."""

    id: UUID
    tenant_id: UUID
    email: str
    name: str
    role: str
    is_active: bool


class PasswordChangeRequest(BaseSchema):
    """Request schema for password change."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)


class PasswordResetRequest(BaseSchema):
    """Request schema for password reset initiation."""

    email: EmailStr


class PasswordResetConfirm(BaseSchema):
    """Request schema for password reset confirmation."""

    token: str
    new_password: str = Field(..., min_length=8)
