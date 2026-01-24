"""
KnowledgeDocument model - Knowledge base for RAG.
"""

import uuid
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

# Note: pgvector support will be added via Alembic migration
# from pgvector.sqlalchemy import Vector

if TYPE_CHECKING:
    from app.models.tenant import Tenant


class DocumentCategory(str, Enum):
    """Knowledge document categories."""

    POLICY = "policy"  # Company policies
    FAQ = "faq"  # Frequently asked questions
    PROCEDURE = "procedure"  # Step-by-step procedures
    PRODUCT = "product"  # Product information
    GENERAL = "general"  # General information


class KnowledgeDocument(Base, UUIDMixin, TimestampMixin):
    """
    KnowledgeDocument model for RAG knowledge base.

    Stores documents with embeddings for semantic search.
    """

    __tablename__ = "knowledge_documents"

    # Tenant relationship
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Document info
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[DocumentCategory] = mapped_column(
        String(100), nullable=False, default=DocumentCategory.GENERAL
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # For chunked documents: reference to parent
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=True,
    )
    chunk_index: Mapped[int | None] = mapped_column(nullable=True)

    # Embedding vector (1536 dimensions for OpenAI text-embedding-3-small)
    # Note: This will be Vector(1536) when pgvector is enabled
    # For now, we'll store as JSONB and migrate later
    embedding: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    # Metadata (JSONB for flexibility)
    # Contains: source_url, author, version, tags, etc.
    document_metadata: Mapped[dict] = mapped_column(
        "metadata",  # Keep the database column name as "metadata"
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Status
    published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="knowledge_documents")

    # Self-referential relationship for chunks
    chunks: Mapped[list["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument",
        backref="parent",
        remote_side="KnowledgeDocument.id",
        cascade="all, delete-orphan",
        single_parent=True,
    )

    # Indexes
    __table_args__ = (
        Index("ix_knowledge_docs_tenant", "tenant_id"),
        Index("ix_knowledge_docs_tenant_category", "tenant_id", "category"),
        Index("ix_knowledge_docs_tenant_published", "tenant_id", "published"),
        Index("ix_knowledge_docs_parent", "parent_id"),
    )

    def __repr__(self) -> str:
        return f"<KnowledgeDocument {self.title}>"
