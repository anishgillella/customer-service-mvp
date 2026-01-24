"""
Tenant management routes.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import AdminUserDep, DBSession
from app.models import Tenant, TenantStatus
from app.schemas import (
    MessageResponse,
    TenantCreate,
    TenantListResponse,
    TenantResponse,
    TenantUpdate,
)

router = APIRouter(prefix="/tenants", tags=["Tenants"])


@router.get("", response_model=TenantListResponse)
async def list_tenants(
    db: DBSession,
    current_user: AdminUserDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status_filter: TenantStatus | None = None,
) -> TenantListResponse:
    """
    List all tenants (admin only).

    Note: In production, this would be restricted to super-admins only.
    For now, any admin can list tenants for demo purposes.
    """
    # Build query
    query = select(Tenant).where(Tenant.deleted_at.is_(None))

    if status_filter:
        query = query.where(Tenant.status == status_filter)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Get paginated results
    query = query.offset(skip).limit(limit).order_by(Tenant.created_at.desc())
    result = await db.execute(query)
    tenants = result.scalars().all()

    return TenantListResponse(
        tenants=[TenantResponse.model_validate(t) for t in tenants],
        total=total,
    )


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    request: TenantCreate,
    db: DBSession,
    current_user: AdminUserDep,
) -> TenantResponse:
    """
    Create a new tenant.

    Note: In production, this would be restricted to super-admins only.
    """
    # Check if slug already exists
    existing = await db.execute(select(Tenant).where(Tenant.slug == request.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tenant with slug '{request.slug}' already exists",
        )

    # Create tenant
    tenant = Tenant(
        name=request.name,
        slug=request.slug,
        type=request.type,
        status=TenantStatus.PENDING,
        support_email=request.support_email,
        website=request.website,
        config=request.config.model_dump() if request.config else {},
    )

    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)

    return TenantResponse.model_validate(tenant)


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
) -> TenantResponse:
    """
    Get tenant by ID.
    """
    result = await db.execute(
        select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
    )
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    return TenantResponse.model_validate(tenant)


@router.put("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: UUID,
    request: TenantUpdate,
    db: DBSession,
    current_user: AdminUserDep,
) -> TenantResponse:
    """
    Update tenant details.
    """
    result = await db.execute(
        select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
    )
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    # Update fields
    if request.name is not None:
        tenant.name = request.name
    if request.support_email is not None:
        tenant.support_email = request.support_email
    if request.website is not None:
        tenant.website = request.website
    if request.status is not None:
        tenant.status = request.status
    if request.config is not None:
        tenant.config = request.config.model_dump()

    await db.commit()
    await db.refresh(tenant)

    return TenantResponse.model_validate(tenant)


@router.delete("/{tenant_id}", response_model=MessageResponse)
async def delete_tenant(
    tenant_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
) -> MessageResponse:
    """
    Soft delete a tenant.
    """
    from datetime import UTC, datetime

    result = await db.execute(
        select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
    )
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    # Soft delete
    tenant.deleted_at = datetime.now(UTC)
    tenant.status = TenantStatus.DELETED

    await db.commit()

    return MessageResponse(message="Tenant deleted successfully")


@router.post("/{tenant_id}/activate", response_model=TenantResponse)
async def activate_tenant(
    tenant_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
) -> TenantResponse:
    """
    Activate a pending or suspended tenant.
    """
    result = await db.execute(
        select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
    )
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    if tenant.status == TenantStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant is already active",
        )

    tenant.status = TenantStatus.ACTIVE
    await db.commit()
    await db.refresh(tenant)

    return TenantResponse.model_validate(tenant)
