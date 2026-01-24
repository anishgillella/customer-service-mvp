"""
User management routes.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import AdminUserDep, CurrentUserDep, DBSession, TenantDep
from app.core.security import hash_password, validate_password_strength
from app.models import User
from app.schemas import (
    MessageResponse,
    UserCreate,
    UserListResponse,
    UserResponse,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=UserListResponse)
async def list_users(
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    include_inactive: bool = False,
) -> UserListResponse:
    """
    List all users in the current tenant.

    Only admins can list users.
    """
    # Build query - only show users from same tenant
    query = select(User).where(User.tenant_id == tenant.id)

    if not include_inactive:
        query = query.where(User.is_active == True)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Get paginated results
    query = query.offset(skip).limit(limit).order_by(User.created_at.desc())
    result = await db.execute(query)
    users = result.scalars().all()

    return UserListResponse(
        users=[UserResponse.model_validate(u) for u in users],
        total=total,
    )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    request: UserCreate,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> UserResponse:
    """
    Create a new user in the current tenant.

    Only admins can create users.
    """
    # Check if email already exists in this tenant
    existing = await db.execute(
        select(User).where(
            User.tenant_id == tenant.id,
            User.email == request.email,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with email '{request.email}' already exists",
        )

    # Validate password strength
    is_valid, error_msg = validate_password_strength(request.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg,
        )

    # Create user
    user = User(
        tenant_id=tenant.id,
        email=request.email,
        password_hash=hash_password(request.password),
        name=request.name,
        role=request.role,
        is_active=True,
        email_verified=False,  # Would need email verification in production
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    return UserResponse.model_validate(user)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> UserResponse:
    """
    Get user by ID.

    Users can view their own profile. Admins can view any user in the tenant.
    """
    # Non-admins can only view themselves
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own profile",
        )

    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant.id,
        )
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse.model_validate(user)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    request: UserUpdate,
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> UserResponse:
    """
    Update user details.

    Users can update their own name/email. Admins can update any user.
    Only admins can change roles or active status.
    """
    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant.id,
        )
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Non-admins can only update themselves
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own profile",
        )

    # Only admins can change role or is_active
    if current_user.role != "admin":
        if request.role is not None or request.is_active is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins can change role or active status",
            )

    # Check email uniqueness if changing email
    if request.email is not None and request.email != user.email:
        existing = await db.execute(
            select(User).where(
                User.tenant_id == tenant.id,
                User.email == request.email,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email '{request.email}' is already in use",
            )

    # Update fields
    if request.email is not None:
        user.email = request.email
    if request.name is not None:
        user.name = request.name
    if request.role is not None:
        user.role = request.role
    if request.is_active is not None:
        user.is_active = request.is_active

    await db.commit()
    await db.refresh(user)

    return UserResponse.model_validate(user)


@router.delete("/{user_id}", response_model=MessageResponse)
async def delete_user(
    user_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> MessageResponse:
    """
    Deactivate a user (soft delete).

    Only admins can delete users.
    """
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )

    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant.id,
        )
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Soft delete by deactivating
    user.is_active = False
    await db.commit()

    return MessageResponse(message="User deactivated successfully")
