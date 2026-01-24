"""
User schemas for CRUD operations.
"""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.models.user import UserRole
from app.schemas.base import BaseSchema, IDTimestampSchema


class UserCreate(BaseSchema):
    """Schema for creating a new user."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=1, max_length=255)
    role: UserRole = UserRole.VIEWER


class UserUpdate(BaseSchema):
    """Schema for updating a user."""

    email: EmailStr | None = None
    name: str | None = Field(None, min_length=1, max_length=255)
    role: UserRole | None = None
    is_active: bool | None = None


class UserResponse(IDTimestampSchema):
    """Response schema for a user."""

    tenant_id: UUID
    email: str
    name: str
    role: UserRole
    is_active: bool
    email_verified: bool
    last_login_at: datetime | None


class UserListResponse(BaseSchema):
    """Response schema for user list."""

    users: list[UserResponse]
    total: int


class UserProfile(BaseSchema):
    """User profile for current user endpoint."""

    id: UUID
    tenant_id: UUID
    email: str
    name: str
    role: UserRole
    is_active: bool
    email_verified: bool
    last_login_at: datetime | None
    tenant_name: str
    tenant_slug: str
