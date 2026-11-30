import httpx
import pytest
from shared.core.models import DocumentChunk, DocumentInfo, EmbeddedChunk
from shared.core.processor import generate_embeddings

SAMPLE_DOC = DocumentInfo(
    file_path="/data/test.md",
    external_id="test-001",
    filename="test.md",
    display_name="Test",
    collection="test_collection",
    source="https://example.com",
)


def _make_chunks(texts: list[str]) -> list[DocumentChunk]:
    """Helper to create DocumentChunk objects from plain text strings."""
    return [
        DocumentChunk(document=SAMPLE_DOC, text=t, chunk_index=i)
        for i, t in enumerate(texts)
    ]


# Fixture for LiteLLM credentials
@pytest.fixture
def litellm_config():
    """Fixture providing LiteLLM service configuration."""
    return {
        "host": "localhost",
        "port": "4000",
        "api_key": "sk-your-litellm-master-key-here",
        "model": "text-embedding-3-large",
    }


class TestGenerateEmbeddings:
    """Test suite for generate_embeddings function."""

    def test_generate_embeddings_empty_chunks(self, litellm_config):
        """Test that empty chunks list returns empty embedded chunks list."""
        result = generate_embeddings(
            chunks=[],
            model=litellm_config["model"],
            litellm_host=litellm_config["host"],
            litellm_port=litellm_config["port"],
            litellm_api_key=litellm_config["api_key"],
        )

        assert result == []
        assert len(result) == 0

    def test_generate_embeddings_two_chunks_success(self, litellm_config):
        """Test that two chunks with short text result in 2 embedded chunks with embeddings."""
        chunks = _make_chunks(["This is chunk 1", "This is chunk 2"])
        result = generate_embeddings(
            chunks=chunks,
            model=litellm_config["model"],
            litellm_host=litellm_config["host"],
            litellm_port=litellm_config["port"],
            litellm_api_key=litellm_config["api_key"],
        )

        assert len(result) == 2
        assert all(isinstance(item, EmbeddedChunk) for item in result)
        assert result[0].text == "This is chunk 1"
        assert result[1].text == "This is chunk 2"
        assert len(result[0].embedding) > 0
        assert len(result[1].embedding) > 0

    def test_generate_embeddings_invalid_model(self, litellm_config):
        """Test that invalid model raises an error."""
        chunks = _make_chunks(["This is chunk 1"])

        with pytest.raises(httpx.HTTPStatusError):
            generate_embeddings(
                chunks=chunks,
                model="invalid-model-name",
                litellm_host=litellm_config["host"],
                litellm_port=litellm_config["port"],
                litellm_api_key=litellm_config["api_key"],
            )

    def test_generate_embeddings_invalid_host(self, litellm_config):
        """Test that invalid litellm host raises a connection error."""
        chunks = _make_chunks(["This is chunk 1"])

        with pytest.raises(httpx.ConnectError):
            generate_embeddings(
                chunks=chunks,
                model=litellm_config["model"],
                litellm_host="invalid-host-that-does-not-exist",
                litellm_port=litellm_config["port"],
                litellm_api_key=litellm_config["api_key"],
            )

    def test_generate_embeddings_invalid_port(self, litellm_config):
        """Test that invalid litellm port raises a connection error."""
        chunks = _make_chunks(["This is chunk 1"])

        with pytest.raises(httpx.ConnectError):
            generate_embeddings(
                chunks=chunks,
                model=litellm_config["model"],
                litellm_host=litellm_config["host"],
                litellm_port="9999",
                litellm_api_key=litellm_config["api_key"],
            )

    def test_generate_embeddings_invalid_api_key(self, litellm_config):
        """Test that invalid API key raises an authentication error."""
        chunks = _make_chunks(["This is chunk 1"])

        with pytest.raises(httpx.HTTPStatusError):
            generate_embeddings(
                chunks=chunks,
                model=litellm_config["model"],
                litellm_host=litellm_config["host"],
                litellm_port=litellm_config["port"],
                litellm_api_key="invalid-api-key",
            )
