import pytest
from shared.core.models import DocumentChunk, DocumentInfo, EmbeddedChunk, StoreResult
from pydantic import ValidationError

REQUIRED_FIELDS = {
    "file_path": "/data/guide.md",
    "external_id": "doc-001",
    "filename": "guide.md",
    "display_name": "Guide",
    "collection": "docs",
    "source": "https://example.com",
}


class TestDocumentInfo:
    """Test suite for the DocumentInfo Pydantic model."""

    def test_valid_creation_with_required_fields(self):
        """Test that a DocumentInfo can be created with only required fields."""
        doc = DocumentInfo(**REQUIRED_FIELDS)

        assert doc.file_path == "/data/guide.md"
        assert doc.external_id == "doc-001"
        assert doc.metadata == {}

    def test_external_id_required_validation_fails_when_missing(self):
        """Test that omitting external_id raises a ValidationError."""
        fields = {k: v for k, v in REQUIRED_FIELDS.items() if k != "external_id"}

        with pytest.raises(ValidationError):
            DocumentInfo(**fields)

    def test_to_dict_omits_empty_fields(self):
        """Test that to_dict excludes empty-string, empty-list and None values."""
        doc = DocumentInfo(**REQUIRED_FIELDS)
        result = doc.to_dict()

        assert "metadata" not in result
        assert "file_path" in result
        assert "external_id" in result

    def test_to_dict_includes_metadata_when_provided(self):
        """Test that to_dict includes metadata when it is non-empty."""
        doc = DocumentInfo(
            **REQUIRED_FIELDS, metadata={"categories": ["engineering", "onboarding"]}
        )
        result = doc.to_dict()

        assert result["metadata"] == {"categories": ["engineering", "onboarding"]}

    def test_from_dict_round_trip(self):
        """Test that from_dict(to_dict()) reproduces the original model."""
        doc = DocumentInfo(**REQUIRED_FIELDS, metadata={"categories": ["ops"]})
        restored = DocumentInfo.from_dict(doc.to_dict())

        assert restored == doc


class TestDocumentChunk:
    """Test suite for the DocumentChunk Pydantic model."""

    def test_valid_creation(self):
        """Test that a DocumentChunk can be created with required fields."""
        doc = DocumentInfo(**REQUIRED_FIELDS)
        chunk = DocumentChunk(document=doc, text="Some chunk text.", chunk_index=0)

        assert chunk.document is doc
        assert chunk.text == "Some chunk text."
        assert chunk.chunk_index == 0

    def test_document_attributes_accessible(self):
        """Test that source document fields are accessible via the document attribute."""
        doc = DocumentInfo(**REQUIRED_FIELDS)
        chunk = DocumentChunk(document=doc, text="Text.", chunk_index=2)

        assert chunk.document.filename == "guide.md"
        assert chunk.document.collection == "docs"


class TestEmbeddedChunk:
    """Test suite for the EmbeddedChunk Pydantic model."""

    def test_valid_creation(self):
        """Test that an EmbeddedChunk can be created with a DocumentChunk and embedding."""
        doc = DocumentInfo(**REQUIRED_FIELDS)
        embedding = [0.1, 0.2, 0.3]
        chunk = EmbeddedChunk(
            document=doc, text="Text.", chunk_index=0, embedding=embedding
        )

        assert chunk.embedding == embedding
        assert chunk.document.external_id == "doc-001"

    def test_missing_embedding_raises(self):
        """Test that omitting embedding raises a ValidationError."""
        doc = DocumentInfo(**REQUIRED_FIELDS)
        with pytest.raises(ValidationError):
            EmbeddedChunk(document=doc, text="Text.", chunk_index=0)


class TestStoreResult:
    """Test suite for the StoreResult Pydantic model."""

    def test_valid_creation(self):
        """Test that a StoreResult can be created with expected fields."""
        result = StoreResult(points_stored=10, collections={"docs": 10})

        assert result.points_stored == 10
        assert result.collections == {"docs": 10}

    def test_empty_collections(self):
        """Test that a StoreResult with zero points is valid."""
        result = StoreResult(points_stored=0, collections={})

        assert result.points_stored == 0
        assert result.collections == {}
