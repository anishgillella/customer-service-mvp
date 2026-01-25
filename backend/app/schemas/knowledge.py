"""
Knowledge document schemas for CRUD operations.
"""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.knowledge_document import DocumentCategory
from app.schemas.base import BaseSchema, IDTimestampSchema


class KnowledgeDocumentBase(BaseSchema):
    """Base knowledge document schema."""

    title: str = Field(..., min_length=1, max_length=255)
    category: DocumentCategory = DocumentCategory.GENERAL
    content: str = Field(..., min_length=1)
    published: bool = True
    document_metadata: dict = Field(default_factory=dict)


class KnowledgeDocumentCreate(KnowledgeDocumentBase):
    """Schema for creating a knowledge document."""

    pass


class KnowledgeDocumentUpdate(BaseSchema):
    """Schema for updating a knowledge document (all fields optional)."""

    title: str | None = Field(None, min_length=1, max_length=255)
    category: DocumentCategory | None = None
    content: str | None = Field(None, min_length=1)
    published: bool | None = None
    document_metadata: dict | None = None


class KnowledgeDocumentResponse(IDTimestampSchema):
    """Response schema for a knowledge document."""

    tenant_id: UUID
    title: str
    category: DocumentCategory
    content: str
    published: bool
    document_metadata: dict


class KnowledgeDocumentListItem(IDTimestampSchema):
    """List item schema for knowledge documents."""

    tenant_id: UUID
    title: str
    category: DocumentCategory
    content_preview: str  # First 200 chars
    published: bool
    word_count: int


class KnowledgeDocumentListResponse(BaseSchema):
    """Response schema for knowledge document list."""

    documents: list[KnowledgeDocumentListItem]
    total: int


class CategoryCount(BaseSchema):
    """Count of documents per category."""

    category: DocumentCategory
    count: int


class KnowledgeStatsResponse(BaseSchema):
    """Statistics about knowledge base."""

    total_documents: int
    published_documents: int
    categories: list[CategoryCount]
