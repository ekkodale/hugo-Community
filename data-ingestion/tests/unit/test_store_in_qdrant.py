"""Unit tests for store_in_qdrant — multi-collection routing.

These tests mock QdrantClient so no live Qdrant instance is required.
"""

from unittest.mock import MagicMock, patch

import pytest
from shared.core.models import DocumentInfo, EmbeddedChunk, StoreResult
from shared.core.processor import store_in_qdrant

EMBEDDING = [0.1, 0.2, 0.3]


def _doc(
    collection: str, filename: str = "doc.md", metadata: dict | None = None
) -> DocumentInfo:
    return DocumentInfo(
        file_path=f"/data/{filename}",
        external_id=f"id-{filename}",
        filename=filename,
        display_name=filename,
        collection=collection,
        source="https://example.com",
        metadata=metadata or {},
    )


def _chunk(
    doc: DocumentInfo,
    text: str = "text",
    index: int = 0,
    page: int | None = None,
) -> EmbeddedChunk:
    return EmbeddedChunk(
        document=doc, text=text, chunk_index=index, embedding=EMBEDDING, page=page
    )


@pytest.fixture
def mock_qdrant():
    """Patch QdrantClient with a MagicMock."""
    with patch("shared.core.processor.QdrantClient") as MockClient:
        client = MagicMock()
        client.collection_exists.return_value = False
        MockClient.return_value = client
        yield client


class TestStoreInQdrantUnit:
    """Unit tests for store_in_qdrant using a mocked QdrantClient."""

    def test_empty_chunks_returns_zero(self, mock_qdrant):
        """Empty input must return StoreResult with 0 points and no collections."""
        result = store_in_qdrant(embedded_chunks=[], qdrant_api_key="key")

        assert result == StoreResult(points_stored=0, collections={})
        mock_qdrant.upsert.assert_not_called()

    def test_single_collection_creates_and_upserts(self, mock_qdrant):
        """Single collection: collection is created once and upserted once."""
        doc = _doc("engineering")
        chunks = [_chunk(doc, "A"), _chunk(doc, "B", index=1)]

        result = store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        mock_qdrant.create_collection.assert_called_once()
        assert mock_qdrant.upsert.call_count == 1
        assert result.points_stored == 2
        assert result.collections == {"engineering": 2}

    def test_multiple_collections_routes_chunks_correctly(self, mock_qdrant):
        """Chunks from different collections must be upserted into their respective collections."""
        chunks = [
            _chunk(_doc("engineering", "a.md"), "chunk-a"),
            _chunk(_doc("hr", "b.md"), "chunk-b"),
            _chunk(_doc("engineering", "c.md"), "chunk-c"),
            _chunk(_doc("finance", "d.md"), "chunk-d"),
        ]

        result = store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        assert result.points_stored == 4
        assert result.collections == {"engineering": 2, "hr": 1, "finance": 1}

        # One upsert call per distinct collection
        assert mock_qdrant.upsert.call_count == 3

        # Verify each upsert targets the correct collection
        upserted_collections = {
            c.kwargs["collection_name"] for c in mock_qdrant.upsert.call_args_list
        }
        assert upserted_collections == {"engineering", "hr", "finance"}

    def test_multiple_collections_creates_each_collection_once(self, mock_qdrant):
        """A new Qdrant collection must be created exactly once per unknown collection."""
        chunks = [
            _chunk(_doc("alpha"), "x"),
            _chunk(_doc("beta"), "y"),
            _chunk(_doc("alpha"), "z"),  # "alpha" seen a second time — no extra create
        ]

        store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        created = [
            c.kwargs["collection_name"]
            for c in mock_qdrant.create_collection.call_args_list
        ]
        assert sorted(created) == ["alpha", "beta"]

    def test_existing_collection_is_not_recreated(self, mock_qdrant):
        """If collection_exists returns True, create_collection must not be called."""
        mock_qdrant.collection_exists.return_value = True

        chunks = [_chunk(_doc("already_exists"), "text")]
        store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        mock_qdrant.create_collection.assert_not_called()

    def test_upsert_payload_contains_collection_specific_fields(self, mock_qdrant):
        """Upserted points must carry the correct filename and collection metadata."""
        doc = _doc("legal", "policy.md")
        chunks = [_chunk(doc, "some legal text")]

        store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        upsert_kwargs = mock_qdrant.upsert.call_args.kwargs
        assert upsert_kwargs["collection_name"] == "legal"
        point = upsert_kwargs["points"][0]
        assert point.payload["filename"] == "policy.md"
        assert point.payload["text"] == "some legal text"

    def test_document_metadata_is_merged_into_payload(self, mock_qdrant):
        """Arbitrary DocumentInfo.metadata (e.g. SharePoint columns) reaches the payload."""
        doc = _doc(
            "sharepoint",
            "report.pdf",
            metadata={
                "parent_path": "/Reports",
                "created": "2026-04-01T09:00:00Z",
                "file_size": 2048,
                "Abteilung": "Bau",
            },
        )
        store_in_qdrant(embedded_chunks=[_chunk(doc, "text")], qdrant_api_key="key")

        payload = mock_qdrant.upsert.call_args.kwargs["points"][0].payload
        assert payload["parent_path"] == "/Reports"
        assert payload["created"] == "2026-04-01T09:00:00Z"
        assert payload["file_size"] == 2048
        assert payload["Abteilung"] == "Bau"
        # base fields still intact
        assert payload["external_id"] == "id-report.pdf"
        assert payload["source"] == "https://example.com"

    def test_payload_carries_page_when_present(self, mock_qdrant):
        """A chunk with a page number stores it in the point payload."""
        chunks = [_chunk(_doc("docs"), "text on page 7", page=7)]

        store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        point = mock_qdrant.upsert.call_args.kwargs["points"][0]
        assert point.payload["page"] == 7

    def test_payload_omits_page_when_none(self, mock_qdrant):
        """A pageless chunk (no provenance) stores no page key at all."""
        chunks = [_chunk(_doc("docs"), "pageless text", page=None)]

        store_in_qdrant(embedded_chunks=chunks, qdrant_api_key="key")

        point = mock_qdrant.upsert.call_args.kwargs["points"][0]
        assert "page" not in point.payload
