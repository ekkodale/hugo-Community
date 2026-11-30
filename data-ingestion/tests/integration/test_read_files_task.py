import tempfile
from pathlib import Path

import pytest
from shared.core.models import DocumentInfo
from modules.local.core.read_files import read_markdown_files


@pytest.fixture
def temp_dir_with_single_md():
    """Fixture: temporary directory with one markdown file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test_document.md"
        test_file.write_text("# Test Document\n\nThis is a test.")
        yield tmpdir, str(test_file)


@pytest.fixture
def temp_dir_with_multiple_md():
    """Fixture: temporary directory with multiple markdown files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "doc1.md").write_text("# Document 1")
        (Path(tmpdir) / "doc2.md").write_text("# Document 2")
        yield tmpdir


@pytest.fixture
def empty_temp_dir():
    """Fixture: empty temporary directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


def test_read_markdown_files_single_document(temp_dir_with_single_md):
    """Test that read_markdown_files returns one DocumentInfo with valid path."""
    tmpdir, expected_file = temp_dir_with_single_md

    result = read_markdown_files(tmpdir)

    assert len(result) == 1, f"Expected 1 document, got {len(result)}"
    assert isinstance(result[0], DocumentInfo)
    assert result[0].file_path == expected_file
    assert result[0].filename == "test_document.md"
    assert result[0].collection == "default_collection"
    assert result[0].source == "unknown"


def test_read_markdown_files_multiple_documents(temp_dir_with_multiple_md):
    """Test that read_markdown_files handles multiple documents."""
    tmpdir = temp_dir_with_multiple_md

    result = read_markdown_files(tmpdir)

    assert len(result) == 2, f"Expected 2 documents, got {len(result)}"
    assert all(isinstance(doc, DocumentInfo) for doc in result)
    filenames = {doc.filename for doc in result}
    assert filenames == {"doc1.md", "doc2.md"}


def test_read_markdown_files_empty_directory(empty_temp_dir):
    """Test that read_markdown_files handles empty directory."""
    tmpdir = empty_temp_dir

    result = read_markdown_files(tmpdir)

    assert len(result) == 0, (
        f"Expected 0 documents in empty directory, got {len(result)}"
    )


def test_read_markdown_files_nonexistent_path():
    """Test that read_markdown_files handles nonexistent path gracefully."""
    result = read_markdown_files("/nonexistent/path")

    assert len(result) == 0, (
        f"Expected 0 documents for nonexistent path, got {len(result)}"
    )


def test_read_markdown_files_custom_collection_and_source(temp_dir_with_single_md):
    """Test that custom collection and source are assigned to documents."""
    tmpdir, _ = temp_dir_with_single_md

    result = read_markdown_files(
        tmpdir, collection="my_col", source="https://example.com"
    )

    assert len(result) == 1
    assert result[0].collection == "my_col"
    assert result[0].source == "https://example.com"
