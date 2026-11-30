from typing import Any

from pydantic import BaseModel, Field
from shared.config import get_qdrant_collection


class DocumentInfo(BaseModel):
    """Represents a single document to be ingested into the vector store.

    Attributes:
        file_path: Absolute path to the source file.
        external_id: Stable unique identifier for this document. Unique accross all documents and input sources.
        filename: Raw file name including extension (e.g. ``"guide.md"``).
        display_name: Human-readable title/name shown in the UI (e.g. ``"Setup Guide"``).
        collection: Qdrant collection that chunks of this document are stored in.
        source: Canonical URL or origin identifier (e.g. ``"https://…"``).
        metadata: Optional dict of extra metadata (e.g. categories, tags, page_structure). Unpacked into the Qdrant payload.
    """

    file_path: str
    external_id: str
    filename: str
    display_name: str | None
    collection: str = Field(default_factory=get_qdrant_collection)
    source: str
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dict, omitting any fields that are empty/None."""
        return {
            k: v
            for k, v in self.model_dump().items()
            if v is not None and v != "" and v != [] and v != {}
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentInfo":
        return cls.model_validate(data)


class DocumentChunk(BaseModel):
    """A single text chunk produced from a :class:`DocumentInfo`.

    Attributes:
        document: The source document this chunk was produced from.
        text: Enriched chunk text (contextualized by the chunker).
        chunk_index: Zero-based position of this chunk within its source document.
        page: 1-based number of the page this chunk starts on, taken from the
            Docling conversion provenance. ``None`` for pageless formats
            (e.g. Markdown) where no provenance is available. Used to build a
            ``#page=N`` anchor on the citation link (e.g. for SharePoint PDFs).
    """

    document: DocumentInfo
    text: str
    chunk_index: int
    page: int | None = None


class EmbeddedChunk(DocumentChunk):
    """A :class:`DocumentChunk` extended with its embedding vector.

    Attributes:
        embedding: Dense vector produced by the embedding model.
    """

    embedding: list[float]


class StoreResult(BaseModel):
    """Result returned by :func:`~core.processor.store_in_qdrant`.

    Attributes:
        points_stored: Total number of Qdrant points upserted.
        collections: Per-collection breakdown of points stored.
    """

    points_stored: int
    collections: dict[str, int]


class Page(BaseModel):
    """Represents a BookStack page from the API.

    Attributes:
        id: Unique page identifier.
        name: Page title.
        slug: URL-friendly page identifier.
        book_id: ID of the book this page belongs to.
        book_slug: URL-friendly book identifier.
        updated_at: ISO 8601 datetime string of last update.
    """

    id: int
    name: str
    slug: str
    book_id: int
    book_slug: str
    updated_at: str


class MarkdownDict(BaseModel):
    """Represents exported markdown file metadata.

    Attributes:
        page_id: ID of the page this markdown was exported from.
        file_path: Absolute path to the exported markdown file.
    """

    page_id: int
    file_path: str


class Chapter(BaseModel):
    """Represents a BookStack chapter from the API.

    Attributes:
        id: Unique chapter identifier.
        name: Chapter title.
        slug: URL-friendly chapter identifier.
        book_id: ID of the book this chapter belongs to.
        pages: List of page objects within this chapter.
    """

    id: int
    name: str
    slug: str
    book_id: int
    pages: list[dict[str, Any]] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    """Represents metadata for a BookStack document.

    Attributes:
        source: Canonical URL to the page.
        collection: Collection identifier.
        page_structure: Hierarchical path.
    """

    source: str
    collection: str
    page_structure: str


class BookstackPagesResult(BaseModel):
    """Result returned by :func:`~core.bookstack.retriever.get_bookstack_pages`.

    Attributes:
        all_pages: IDs of every page currently in BookStack (unfiltered).
            Used to detect deletions by comparing against Qdrant.
        updated_pages: Subset of pages updated after the requested cutoff.
            Used as the ingestion (upsert) payload.
    """

    all_pages: list[int]
    updated_pages: list[Page]
