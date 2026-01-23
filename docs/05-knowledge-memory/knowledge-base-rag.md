# Knowledge Base & RAG

## Overview

The knowledge base provides AI agents with access to policies, FAQs, procedures, and other documentation specific to each tenant. We use RAG (Retrieval-Augmented Generation) to find relevant information and include it in agent context.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         KNOWLEDGE BASE SYSTEM                                │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                     DOCUMENT INGESTION                               │  │
│   │                                                                      │  │
│   │   ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐   │  │
│   │   │  Markdown │   │   PDF     │   │   HTML    │   │   Text    │   │  │
│   │   └─────┬─────┘   └─────┬─────┘   └─────┬─────┘   └─────┬─────┘   │  │
│   │         │               │               │               │         │  │
│   │         └───────────────┴───────┬───────┴───────────────┘         │  │
│   │                                 ▼                                  │  │
│   │                        ┌───────────────┐                          │  │
│   │                        │   CHUNKING    │                          │  │
│   │                        │   & PARSING   │                          │  │
│   │                        └───────┬───────┘                          │  │
│   │                                │                                   │  │
│   │                                ▼                                   │  │
│   │                        ┌───────────────┐                          │  │
│   │                        │  EMBEDDING    │                          │  │
│   │                        │ (OpenAI API)  │                          │  │
│   │                        └───────┬───────┘                          │  │
│   │                                │                                   │  │
│   │                                ▼                                   │  │
│   │                        ┌───────────────┐                          │  │
│   │                        │   pgvector    │                          │  │
│   │                        │   STORAGE     │                          │  │
│   │                        └───────────────┘                          │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                      RAG RETRIEVAL                                   │  │
│   │                                                                      │  │
│   │   Query → Embed → Similarity Search → Rerank → Context Assembly    │  │
│   │                                                                      │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Document Types

### Supported Content

| Category | Examples | Priority |
|----------|----------|----------|
| **Policies** | Refund policy, baggage policy, COVID policy | High |
| **FAQs** | Common questions and answers | Medium |
| **Procedures** | How to rebook, claim compensation | High |
| **Route Info** | Visa requirements, layover info | Medium |
| **General** | About the airline, contact info | Low |

### Document Structure

```python
@dataclass
class KnowledgeDocument:
    """
    A document in the knowledge base.
    """
    id: UUID
    tenant_id: UUID

    # Content
    title: str
    category: DocumentCategory
    content: str                    # Full text content
    summary: Optional[str]          # Brief summary

    # Metadata
    tags: List[str]
    effective_date: Optional[date]  # When this policy takes effect
    expiry_date: Optional[date]     # When it expires
    version: str
    source_url: Optional[str]

    # Status
    published: bool
    created_at: datetime
    updated_at: datetime

    # Chunks (after processing)
    chunks: List[DocumentChunk]


@dataclass
class DocumentChunk:
    """
    A searchable chunk of a document.
    """
    id: UUID
    document_id: UUID
    tenant_id: UUID

    # Content
    content: str                    # Chunk text
    chunk_index: int                # Position in document

    # Embedding
    embedding: List[float]          # 1536-dim vector (OpenAI)

    # Metadata for filtering
    category: DocumentCategory
    tags: List[str]


class DocumentCategory(Enum):
    POLICY = "policy"
    FAQ = "faq"
    PROCEDURE = "procedure"
    ROUTE_INFO = "route_info"
    GENERAL = "general"
```

---

## Document Ingestion

### Chunking Strategy

```python
class DocumentChunker:
    """
    Chunks documents for embedding.
    """

    def __init__(
        self,
        chunk_size: int = 500,       # Target tokens per chunk
        chunk_overlap: int = 50,      # Overlap tokens
        min_chunk_size: int = 100     # Minimum chunk size
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.tokenizer = tiktoken.encoding_for_model("text-embedding-3-small")

    def chunk_document(self, document: KnowledgeDocument) -> List[DocumentChunk]:
        """
        Split document into overlapping chunks.
        """

        # Parse content based on format
        if document.content.startswith("#"):
            # Markdown - chunk by sections
            chunks = self._chunk_markdown(document.content)
        else:
            # Plain text - chunk by paragraphs then size
            chunks = self._chunk_text(document.content)

        return [
            DocumentChunk(
                id=uuid4(),
                document_id=document.id,
                tenant_id=document.tenant_id,
                content=chunk_text,
                chunk_index=i,
                category=document.category,
                tags=document.tags,
                embedding=[]  # Filled later
            )
            for i, chunk_text in enumerate(chunks)
        ]

    def _chunk_markdown(self, content: str) -> List[str]:
        """
        Chunk markdown by headers, keeping context.
        """
        sections = []
        current_section = []
        current_header = ""

        for line in content.split("\n"):
            if line.startswith("#"):
                # New section
                if current_section:
                    sections.append((current_header, "\n".join(current_section)))
                current_header = line
                current_section = [line]
            else:
                current_section.append(line)

        if current_section:
            sections.append((current_header, "\n".join(current_section)))

        # Further chunk large sections
        chunks = []
        for header, text in sections:
            if self._token_count(text) > self.chunk_size:
                sub_chunks = self._chunk_by_size(text)
                for i, sub in enumerate(sub_chunks):
                    # Include header in each sub-chunk for context
                    if i > 0:
                        chunks.append(f"{header}\n\n{sub}")
                    else:
                        chunks.append(sub)
            else:
                chunks.append(text)

        return chunks

    def _chunk_by_size(self, text: str) -> List[str]:
        """
        Chunk text by token size with overlap.
        """
        tokens = self.tokenizer.encode(text)
        chunks = []

        start = 0
        while start < len(tokens):
            end = start + self.chunk_size
            chunk_tokens = tokens[start:end]
            chunk_text = self.tokenizer.decode(chunk_tokens)
            chunks.append(chunk_text)
            start = end - self.chunk_overlap

        return chunks

    def _token_count(self, text: str) -> int:
        return len(self.tokenizer.encode(text))
```

### Embedding Generation

```python
class EmbeddingService:
    """
    Generates embeddings using OpenAI API via OpenRouter.
    """

    MODEL = "text-embedding-3-small"
    BATCH_SIZE = 100

    def __init__(self, openrouter_client: OpenRouterClient):
        self.client = openrouter_client

    async def embed_chunks(
        self,
        chunks: List[DocumentChunk]
    ) -> List[DocumentChunk]:
        """
        Generate embeddings for all chunks.
        """

        texts = [chunk.content for chunk in chunks]

        # Batch requests
        embeddings = []
        for i in range(0, len(texts), self.BATCH_SIZE):
            batch = texts[i:i + self.BATCH_SIZE]
            batch_embeddings = await self._embed_batch(batch)
            embeddings.extend(batch_embeddings)

        # Attach embeddings to chunks
        for chunk, embedding in zip(chunks, embeddings):
            chunk.embedding = embedding

        return chunks

    async def _embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a batch of texts.
        """
        response = await self.client.embeddings.create(
            model=self.MODEL,
            input=texts
        )
        return [item.embedding for item in response.data]

    async def embed_query(self, query: str) -> List[float]:
        """
        Embed a search query.
        """
        response = await self.client.embeddings.create(
            model=self.MODEL,
            input=[query]
        )
        return response.data[0].embedding
```

---

## Storage (pgvector)

### Schema

```sql
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Knowledge documents table
CREATE TABLE knowledge_documents (
    id UUID PRIMARY KEY,
    tenant_id UUID REFERENCES tenants(id),
    title VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL,
    content TEXT NOT NULL,
    summary TEXT,
    tags JSONB DEFAULT '[]',
    published BOOLEAN DEFAULT true,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Document chunks with embeddings
CREATE TABLE document_chunks (
    id UUID PRIMARY KEY,
    document_id UUID REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    tenant_id UUID REFERENCES tenants(id),
    content TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    category VARCHAR(50) NOT NULL,
    tags JSONB DEFAULT '[]',
    embedding VECTOR(1536),  -- OpenAI text-embedding-3-small dimension
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Create index for similarity search
CREATE INDEX ix_chunks_embedding ON document_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Index for tenant filtering
CREATE INDEX ix_chunks_tenant ON document_chunks(tenant_id);

-- Index for category filtering
CREATE INDEX ix_chunks_category ON document_chunks(tenant_id, category);
```

### Repository

```python
class KnowledgeRepository:
    """
    Database operations for knowledge base.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def insert_document(
        self,
        document: KnowledgeDocument
    ) -> KnowledgeDocument:
        """Insert document and its chunks."""

        # Insert document
        await self.db.execute(
            insert(knowledge_documents).values(
                id=document.id,
                tenant_id=document.tenant_id,
                title=document.title,
                category=document.category.value,
                content=document.content,
                tags=document.tags,
                published=document.published
            )
        )

        # Insert chunks
        for chunk in document.chunks:
            await self.db.execute(
                insert(document_chunks).values(
                    id=chunk.id,
                    document_id=document.id,
                    tenant_id=document.tenant_id,
                    content=chunk.content,
                    chunk_index=chunk.chunk_index,
                    category=chunk.category.value,
                    tags=chunk.tags,
                    embedding=chunk.embedding
                )
            )

        await self.db.commit()
        return document

    async def similarity_search(
        self,
        query_embedding: List[float],
        tenant_id: UUID,
        limit: int = 5,
        category: Optional[DocumentCategory] = None,
        min_similarity: float = 0.7
    ) -> List[ChunkWithScore]:
        """
        Find similar chunks using cosine similarity.
        """

        # Build query
        query = select(
            document_chunks.c.id,
            document_chunks.c.content,
            document_chunks.c.document_id,
            document_chunks.c.category,
            (1 - document_chunks.c.embedding.cosine_distance(query_embedding)).label("similarity")
        ).where(
            document_chunks.c.tenant_id == tenant_id
        )

        if category:
            query = query.where(document_chunks.c.category == category.value)

        query = query.order_by(
            document_chunks.c.embedding.cosine_distance(query_embedding)
        ).limit(limit)

        result = await self.db.execute(query)
        rows = result.fetchall()

        return [
            ChunkWithScore(
                chunk_id=row.id,
                content=row.content,
                document_id=row.document_id,
                category=row.category,
                similarity=row.similarity
            )
            for row in rows
            if row.similarity >= min_similarity
        ]
```

---

## RAG Retrieval

### Search Service

```python
class KnowledgeSearchService:
    """
    RAG-based knowledge retrieval.
    """

    def __init__(
        self,
        repository: KnowledgeRepository,
        embedding_service: EmbeddingService,
        cache: RedisCache
    ):
        self.repository = repository
        self.embedding = embedding_service
        self.cache = cache

    async def search(
        self,
        query: str,
        tenant_id: UUID,
        limit: int = 5,
        category: Optional[DocumentCategory] = None,
        include_context: bool = True
    ) -> SearchResult:
        """
        Search knowledge base for relevant content.
        """

        # Check cache
        cache_key = f"kb:{tenant_id}:{hash(query)}:{limit}:{category}"
        cached = await self.cache.get(cache_key)
        if cached:
            return SearchResult(**cached)

        # Embed query
        query_embedding = await self.embedding.embed_query(query)

        # Search chunks
        chunks = await self.repository.similarity_search(
            query_embedding=query_embedding,
            tenant_id=tenant_id,
            limit=limit * 2,  # Get more for reranking
            category=category
        )

        # Rerank results
        reranked = await self._rerank(query, chunks)

        # Get context (adjacent chunks)
        if include_context:
            reranked = await self._add_context(reranked)

        # Build result
        result = SearchResult(
            query=query,
            results=[
                SearchHit(
                    content=chunk.content,
                    document_id=chunk.document_id,
                    category=chunk.category,
                    score=chunk.similarity,
                    context=chunk.context if include_context else None
                )
                for chunk in reranked[:limit]
            ]
        )

        # Cache for 5 minutes
        await self.cache.set(cache_key, result.dict(), ttl=300)

        return result

    async def _rerank(
        self,
        query: str,
        chunks: List[ChunkWithScore]
    ) -> List[ChunkWithScore]:
        """
        Rerank results using LLM for better relevance.
        Optional: Use a reranking model or LLM.
        """
        # For MVP, just use similarity scores
        return sorted(chunks, key=lambda c: c.similarity, reverse=True)

    async def _add_context(
        self,
        chunks: List[ChunkWithScore]
    ) -> List[ChunkWithScore]:
        """
        Add surrounding chunks for more context.
        """
        for chunk in chunks:
            # Get previous and next chunks from same document
            context_chunks = await self.repository.get_adjacent_chunks(
                document_id=chunk.document_id,
                chunk_index=chunk.chunk_index,
                window=1
            )
            chunk.context = " ".join([c.content for c in context_chunks])

        return chunks
```

---

## AI Agent Tool

### Search Knowledge Base

```python
@tool(name="search_knowledge_base")
async def search_knowledge_base(
    query: str,
    category: Optional[str] = None
) -> Dict[str, Any]:
    """
    Search the knowledge base for relevant information.

    Use this tool to find policies, FAQs, procedures, and other
    documentation. Always search before answering policy questions.

    Args:
        query: Natural language search query
        category: Optional filter - "policy", "faq", "procedure"

    Returns:
        Relevant knowledge base articles
    """

    service = get_knowledge_search_service()

    result = await service.search(
        query=query,
        tenant_id=get_current_tenant_id(),
        limit=3,
        category=DocumentCategory(category) if category else None
    )

    if not result.results:
        return {
            "success": True,
            "found": False,
            "message": "I couldn't find specific information about that in our knowledge base."
        }

    return {
        "success": True,
        "found": True,
        "results": [
            {
                "content": hit.content,
                "category": hit.category,
                "relevance": hit.score
            }
            for hit in result.results
        ],
        "message": f"Found {len(result.results)} relevant articles."
    }
```

---

## Admin Management

### Document CRUD API

```python
@router.post("/knowledge")
async def create_document(
    request: CreateDocumentRequest,
    tenant_id: UUID = Depends(get_current_tenant)
) -> DocumentResponse:
    """Create a new knowledge document."""

    service = get_knowledge_service()
    document = await service.create_document(
        tenant_id=tenant_id,
        title=request.title,
        category=request.category,
        content=request.content,
        tags=request.tags
    )

    return DocumentResponse(
        id=document.id,
        title=document.title,
        category=document.category.value,
        created_at=document.created_at
    )


@router.put("/knowledge/{document_id}")
async def update_document(
    document_id: UUID,
    request: UpdateDocumentRequest,
    tenant_id: UUID = Depends(get_current_tenant)
) -> DocumentResponse:
    """Update an existing document (re-embeds chunks)."""

    service = get_knowledge_service()
    document = await service.update_document(
        document_id=document_id,
        tenant_id=tenant_id,
        **request.dict(exclude_unset=True)
    )

    return DocumentResponse.from_document(document)


@router.delete("/knowledge/{document_id}")
async def delete_document(
    document_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant)
):
    """Delete a document and its chunks."""

    service = get_knowledge_service()
    await service.delete_document(document_id, tenant_id)

    return {"status": "deleted"}
```

---

## Example Knowledge Content

### Refund Policy (Markdown)

```markdown
# Refund Policy

## Refundable Tickets

Refundable tickets (fare classes Y, B, J, F) can be cancelled for a full refund.

- **Processing time**: 5-7 business days
- **Refund method**: Original payment method
- **Fee**: No cancellation fee

## Non-Refundable Tickets

Non-refundable tickets (fare classes M, K, L, Q) have the following rules:

### Within 24 Hours of Booking
- Full refund available if cancelled within 24 hours of booking
- Must be more than 7 days before departure

### After 24 Hours
- **Cancellation fee**: $200 per passenger
- **Credit**: Remaining value issued as travel credit
- **Credit validity**: 12 months from issue date

## Weather and Cancellation by Airline

If your flight is cancelled by the airline:
- Full refund available regardless of fare type
- Or rebooking on next available flight
- No fees charged
```

### FAQ Example

```markdown
# Frequently Asked Questions

## Baggage

### How much baggage can I bring?

**Carry-on allowance:**
- 1 carry-on bag (max 22" x 14" x 9")
- 1 personal item (purse, laptop bag)

**Checked baggage:**
- Economy: First bag $35, second bag $45
- Business/First: 2 bags included
- Maximum weight: 50 lbs per bag

### What if my baggage is delayed?

If your baggage doesn't arrive with your flight:
1. Report to baggage services at the airport
2. Get a file reference number
3. Track at baggage.skyway.com
4. We deliver to your address when found
5. Reimbursement for essentials up to $50/day
```
