"""
Knowledge base routes - CRUD for knowledge documents.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import AdminUserDep, CurrentUserDep, DBSession, TenantDep
from app.models import KnowledgeDocument
from app.models.knowledge_document import DocumentCategory
from app.schemas.base import MessageResponse
from app.schemas.knowledge import (
    CategoryCount,
    KnowledgeDocumentCreate,
    KnowledgeDocumentListItem,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
    KnowledgeDocumentUpdate,
    KnowledgeStatsResponse,
)

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


@router.get("", response_model=KnowledgeDocumentListResponse)
async def list_knowledge_documents(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    category: DocumentCategory | None = Query(None, description="Filter by category"),
    search: str | None = Query(None, description="Search in title and content"),
    published_only: bool = Query(False, description="Only show published documents"),
) -> KnowledgeDocumentListResponse:
    """
    List knowledge documents for the current tenant.
    """
    # Build query
    query = select(KnowledgeDocument).where(KnowledgeDocument.tenant_id == tenant.id)

    # Apply filters
    if category:
        query = query.where(KnowledgeDocument.category == category.value)

    if published_only:
        query = query.where(KnowledgeDocument.published == True)

    if search:
        search_term = f"%{search}%"
        query = query.where(
            (KnowledgeDocument.title.ilike(search_term))
            | (KnowledgeDocument.content.ilike(search_term))
        )

    # Only get parent documents (not chunks)
    query = query.where(KnowledgeDocument.parent_id.is_(None))

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Get paginated results
    query = query.order_by(KnowledgeDocument.updated_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    documents = result.scalars().all()

    items = []
    for doc in documents:
        content_preview = doc.content[:200] + "..." if len(doc.content) > 200 else doc.content
        word_count = len(doc.content.split())
        items.append(
            KnowledgeDocumentListItem(
                id=doc.id,
                tenant_id=doc.tenant_id,
                title=doc.title,
                category=doc.category,
                content_preview=content_preview,
                published=doc.published,
                word_count=word_count,
                created_at=doc.created_at,
                updated_at=doc.updated_at,
            )
        )

    return KnowledgeDocumentListResponse(documents=items, total=total)


@router.post("", response_model=KnowledgeDocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_knowledge_document(
    request: KnowledgeDocumentCreate,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> KnowledgeDocumentResponse:
    """
    Create a new knowledge document.

    Only admins can create documents.
    """
    # Check for duplicate title
    existing = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.tenant_id == tenant.id,
            KnowledgeDocument.title == request.title,
            KnowledgeDocument.parent_id.is_(None),
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document with title '{request.title}' already exists",
        )

    document = KnowledgeDocument(
        tenant_id=tenant.id,
        title=request.title,
        category=request.category,
        content=request.content,
        published=request.published,
        document_metadata=request.document_metadata,
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    return KnowledgeDocumentResponse(
        id=document.id,
        tenant_id=document.tenant_id,
        title=document.title,
        category=document.category,
        content=document.content,
        published=document.published,
        document_metadata=document.document_metadata,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.get("/stats", response_model=KnowledgeStatsResponse)
async def get_knowledge_stats(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> KnowledgeStatsResponse:
    """
    Get knowledge base statistics.
    """
    # Total documents (not chunks)
    total = await db.scalar(
        select(func.count(KnowledgeDocument.id))
        .where(
            KnowledgeDocument.tenant_id == tenant.id,
            KnowledgeDocument.parent_id.is_(None),
        )
    ) or 0

    # Published documents
    published = await db.scalar(
        select(func.count(KnowledgeDocument.id))
        .where(
            KnowledgeDocument.tenant_id == tenant.id,
            KnowledgeDocument.parent_id.is_(None),
            KnowledgeDocument.published == True,
        )
    ) or 0

    # Category counts
    category_query = (
        select(
            KnowledgeDocument.category,
            func.count(KnowledgeDocument.id).label("count"),
        )
        .where(
            KnowledgeDocument.tenant_id == tenant.id,
            KnowledgeDocument.parent_id.is_(None),
        )
        .group_by(KnowledgeDocument.category)
    )
    category_result = await db.execute(category_query)
    category_rows = category_result.all()

    categories = [
        CategoryCount(category=row.category, count=row.count)
        for row in category_rows
    ]

    return KnowledgeStatsResponse(
        total_documents=total,
        published_documents=published,
        categories=categories,
    )


@router.get("/{document_id}", response_model=KnowledgeDocumentResponse)
async def get_knowledge_document(
    document_id: UUID,
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> KnowledgeDocumentResponse:
    """
    Get a knowledge document by ID.
    """
    result = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant.id,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return KnowledgeDocumentResponse(
        id=document.id,
        tenant_id=document.tenant_id,
        title=document.title,
        category=document.category,
        content=document.content,
        published=document.published,
        document_metadata=document.document_metadata,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.patch("/{document_id}", response_model=KnowledgeDocumentResponse)
async def update_knowledge_document(
    document_id: UUID,
    request: KnowledgeDocumentUpdate,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> KnowledgeDocumentResponse:
    """
    Update a knowledge document.

    Only admins can update documents.
    """
    result = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant.id,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # Check title uniqueness if changing
    if request.title is not None and request.title != document.title:
        existing = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.tenant_id == tenant.id,
                KnowledgeDocument.title == request.title,
                KnowledgeDocument.parent_id.is_(None),
                KnowledgeDocument.id != document_id,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Document with title '{request.title}' already exists",
            )

    # Update fields
    if request.title is not None:
        document.title = request.title
    if request.category is not None:
        document.category = request.category
    if request.content is not None:
        document.content = request.content
    if request.published is not None:
        document.published = request.published
    if request.document_metadata is not None:
        document.document_metadata = request.document_metadata

    await db.commit()
    await db.refresh(document)

    return KnowledgeDocumentResponse(
        id=document.id,
        tenant_id=document.tenant_id,
        title=document.title,
        category=document.category,
        content=document.content,
        published=document.published,
        document_metadata=document.document_metadata,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


@router.delete("/{document_id}", response_model=MessageResponse)
async def delete_knowledge_document(
    document_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> MessageResponse:
    """
    Delete a knowledge document.

    Only admins can delete documents.
    """
    result = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant.id,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    await db.delete(document)
    await db.commit()

    return MessageResponse(message="Document deleted successfully")


@router.post("/{document_id}/toggle-publish", response_model=KnowledgeDocumentResponse)
async def toggle_publish_status(
    document_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> KnowledgeDocumentResponse:
    """
    Toggle the published status of a document.

    Only admins can toggle publish status.
    """
    result = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant.id,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    document.published = not document.published
    await db.commit()
    await db.refresh(document)

    return KnowledgeDocumentResponse(
        id=document.id,
        tenant_id=document.tenant_id,
        title=document.title,
        category=document.category,
        content=document.content,
        published=document.published,
        document_metadata=document.document_metadata,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )
