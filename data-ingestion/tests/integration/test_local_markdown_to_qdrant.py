import os
import tempfile
from pathlib import Path

import pytest
from shared.core.models import DocumentChunk, DocumentInfo, EmbeddedChunk, StoreResult
from shared.core.processor import chunk_documents, generate_embeddings, store_in_qdrant
from modules.local.core.read_files import read_markdown_files


@pytest.fixture
def temp_markdown_files():
    """Fixture: temporary directory with sample markdown files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create sample markdown files
        (Path(tmpdir) / "doc1.md").write_text(
            "# Introduction\n\nThis is a test document about AI."
        )
        (Path(tmpdir) / "doc2.md").write_text(
            "# Chapter 2\n\nThis discusses machine learning concepts."
        )
        yield tmpdir


def test_full_markdown_to_qdrant_pipeline(temp_markdown_files):
    """Test the complete pipeline: read -> chunk -> embed -> store.

    Note: This test requires external services to be running:
    - LiteLLM at localhost:4000
    - Qdrant at localhost:6333
    """
    tmpdir = temp_markdown_files

    # Step 1: Read markdown files
    documents = read_markdown_files(
        tmpdir,
        collection="test_collection",
        source="http://example.com/test-documents",
    )
    assert len(documents) == 2, f"Expected 2 documents, got {len(documents)}"
    assert all(isinstance(doc, DocumentInfo) for doc in documents)

    # Step 2: Chunk documents
    chunks = chunk_documents(documents)
    assert len(chunks) > 0, "Expected at least one chunk"
    assert all(isinstance(chunk, DocumentChunk) for chunk in chunks)

    # Step 3: Generate embeddings using real LiteLLM service
    embedded_chunks = generate_embeddings(
        chunks=chunks,
        model="text-embedding-3-large",
        litellm_host="localhost",
        litellm_port="4000",
        litellm_api_key="sk-your-litellm-master-key-here",
    )

    assert len(embedded_chunks) == len(chunks), "Should have one embedding per chunk"
    assert all(isinstance(ec, EmbeddedChunk) for ec in embedded_chunks)
    assert all(len(ec.embedding) > 0 for ec in embedded_chunks)

    # Step 4: Store in Qdrant using real Qdrant service
    result = store_in_qdrant(
        embedded_chunks=embedded_chunks,
        qdrant_api_key=os.getenv("QDRANT_API_KEY", "CHANGE_ME_qdrant_api_key"),
        qdrant_host="localhost",
        qdrant_port="6333",
    )

    assert isinstance(result, StoreResult)
    assert result.points_stored == len(embedded_chunks)
    assert result.points_stored > 0
    assert "test_collection" in result.collections
