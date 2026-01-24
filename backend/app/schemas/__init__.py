"""
Pydantic schemas for API request/response validation.
"""

from app.schemas.base import (
    BaseSchema,
    ErrorResponse,
    IDSchema,
    IDTimestampSchema,
    MessageResponse,
    TimestampSchema,
)
from app.schemas.auth import (
    CurrentUser,
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenPayload,
    TokenResponse,
)
from app.schemas.tenant import (
    BrandingConfig,
    ChannelConfig,
    ChannelsConfig,
    EscalationConfig,
    PoliciesConfig,
    TenantConfig,
    TenantCreate,
    TenantListResponse,
    TenantResponse,
    TenantUpdate,
    VoiceConfig,
)
from app.schemas.user import (
    UserCreate,
    UserListResponse,
    UserProfile,
    UserResponse,
    UserUpdate,
)
from app.schemas.conversation import (
    ConversationCreate,
    ConversationEndRequest,
    ConversationResponse,
    ConversationStateResponse,
    CustomerInfoCreate,
    MessageCreate,
    MessageResponse as ConversationMessageResponse,
    ToolCallInfo,
)

__all__ = [
    # Base
    "BaseSchema",
    "TimestampSchema",
    "IDSchema",
    "IDTimestampSchema",
    "MessageResponse",
    "ErrorResponse",
    # Auth
    "LoginRequest",
    "TokenPayload",
    "TokenResponse",
    "RefreshTokenRequest",
    "CurrentUser",
    "PasswordChangeRequest",
    "PasswordResetRequest",
    "PasswordResetConfirm",
    # Tenant
    "BrandingConfig",
    "VoiceConfig",
    "ChannelConfig",
    "ChannelsConfig",
    "EscalationConfig",
    "PoliciesConfig",
    "TenantConfig",
    "TenantCreate",
    "TenantUpdate",
    "TenantResponse",
    "TenantListResponse",
    # User
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserListResponse",
    "UserProfile",
    # Conversation
    "ConversationCreate",
    "ConversationResponse",
    "ConversationStateResponse",
    "ConversationEndRequest",
    "CustomerInfoCreate",
    "MessageCreate",
    "ConversationMessageResponse",
    "ToolCallInfo",
]
