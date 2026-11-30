import os
import shutil
import tempfile

import pytest
import requests
from dotenv import load_dotenv

from src.data_ingestion.dags.modules.bookstack.core.retriever import (
    get_bookstack_pages,
    get_bookstack_pages_markdown,
    get_bookstack_pages_metadata,
    process_bookstack_pages,
)
from src.data_ingestion.dags.shared.core.models import Page

# Load environment variables from .env file before running tests
load_dotenv(
    os.path.join(os.path.dirname(__file__), "../../../_docker", ".env.bookstack")
)


@pytest.fixture
def bookstack_config():
    """Load BookStack configuration from environment variables."""
    return {
        "host": "localhost",
        "port": "6875",
        "token_id": os.getenv("BOOKSTACK_API_TOKEN_ID"),
        "token_secret": os.getenv("BOOKSTACK_API_TOKEN_SECRET"),
        "timeout": 30,
    }


def test_get_bookstack_pages_with_wrong_credentials():
    """Test that wrong credentials raise an error."""
    with pytest.raises(requests.exceptions.RequestException):
        get_bookstack_pages(
            bookstack_host="localhost",
            bookstack_port=6875,
            token_id="invalid_token_id",
            token_secret="invalid_token_secret",
            timeout=30,
        )


def test_get_bookstack_pages_with_valid_credentials(bookstack_config):
    """Test that valid credentials return pages with length > 0."""
    # Skip if credentials are not configured
    if not bookstack_config["token_id"] or not bookstack_config["token_secret"]:
        pytest.skip("BookStack credentials not configured in environment variables")

    get_pages_result = get_bookstack_pages(
        bookstack_host=bookstack_config["host"],
        bookstack_port=bookstack_config["port"],
        token_id=bookstack_config["token_id"],
        token_secret=bookstack_config["token_secret"],
        timeout=bookstack_config["timeout"],
    )

    pages = get_pages_result.updated_pages

    assert isinstance(pages, list)
    assert len(pages) > 0

    # Verify that pages have expected structure
    for page in pages:
        assert page.id is not None
        assert page.name is not None


def test_get_bookstack_pages_markdown(bookstack_config):
    """Test markdown retrieval for a page with id=1."""
    # Skip if credentials are not configured
    if not bookstack_config["token_id"] or not bookstack_config["token_secret"]:
        pytest.skip("BookStack credentials not configured in environment variables")

    # Create a mock Page object with id=1
    pages = [
        Page(
            id=1,
            name="Test Page",
            slug="test-page",
            book_id=1,
            book_slug="test-book",
            updated_at="2024-01-01T12:00:00Z",
        )
    ]

    run_id = "test_run_markdown"
    markdown_data = get_bookstack_pages_markdown(
        pages=pages,
        bookstack_host=bookstack_config["host"],
        bookstack_port=bookstack_config["port"],
        token_id=bookstack_config["token_id"],
        token_secret=bookstack_config["token_secret"],
        run_id=run_id,
        timeout=bookstack_config["timeout"],
    )

    try:
        assert isinstance(markdown_data, list)
        assert len(markdown_data) == 1

        # Verify the structure
        item = markdown_data[0]
        assert item.page_id == 1
        assert item.file_path is not None

        # Verify the file exists and has content
        file_path = item.file_path
        assert isinstance(file_path, str)
        assert os.path.exists(file_path)

        # Verify the markdown content is not empty
        with open(file_path, encoding="utf-8") as f:
            content = f.read()
        assert len(content) > 0
        assert isinstance(content, str)
    finally:
        # Cleanup temp directory
        safe_run_id = run_id.replace("/", "_").replace(":", "_")
        temp_dir = os.path.join(
            tempfile.gettempdir(), f"bookstack_markdown_{safe_run_id}"
        )
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)


def test_get_bookstack_pages_metadata(bookstack_config):
    """Test metadata retrieval for BookStack pages."""
    # Skip if credentials are not configured
    if not bookstack_config["token_id"] or not bookstack_config["token_secret"]:
        pytest.skip("BookStack credentials not configured in environment variables")

    # Get actual pages
    get_pages_result = get_bookstack_pages(
        bookstack_host=bookstack_config["host"],
        bookstack_port=bookstack_config["port"],
        token_id=bookstack_config["token_id"],
        token_secret=bookstack_config["token_secret"],
        timeout=bookstack_config["timeout"],
    )

    pages = get_pages_result.updated_pages

    # Get metadata for pages (limit to first page for testing)
    pages_to_test = pages[:1] if pages else []

    if not pages_to_test:
        pytest.skip("No pages available to test metadata retrieval")

    metadata_list = get_bookstack_pages_metadata(
        pages=pages_to_test,
        bookstack_host=bookstack_config["host"],
        bookstack_port=bookstack_config["port"],
        token_id=bookstack_config["token_id"],
        token_secret=bookstack_config["token_secret"],
        timeout=bookstack_config["timeout"],
    )

    # Verify the metadata
    assert isinstance(metadata_list, list)
    assert len(metadata_list) == 1

    metadata = metadata_list[0]
    assert metadata.source is not None
    assert metadata.collection is not None
    assert metadata.page_structure is not None

    # Verify source URL format
    assert metadata.source.startswith("http://")
    assert "/books/" in metadata.source
    assert "/page/" in metadata.source

    # Verify page structure format (should be book_slug/page_slug or book_slug/chapter_slug/page_slug)
    assert "/" in metadata.page_structure


def test_process_bookstack_pages(bookstack_config):
    """Test that process_bookstack_pages correctly merges page data with markdown info."""
    # Skip if credentials are not configured
    if not bookstack_config["token_id"] or not bookstack_config["token_secret"]:
        pytest.skip("BookStack credentials not configured in environment variables")

    # Get actual pages
    get_pages_result = get_bookstack_pages(
        bookstack_host=bookstack_config["host"],
        bookstack_port=bookstack_config["port"],
        token_id=bookstack_config["token_id"],
        token_secret=bookstack_config["token_secret"],
        timeout=bookstack_config["timeout"],
    )

    pages = get_pages_result.updated_pages

    # Get markdown for pages (limit to first page for testing)
    pages_to_export = pages[:1] if pages else []
    run_id = "test_run_process"

    try:
        markdown_data = get_bookstack_pages_markdown(
            pages=pages_to_export,
            bookstack_host=bookstack_config["host"],
            bookstack_port=bookstack_config["port"],
            token_id=bookstack_config["token_id"],
            token_secret=bookstack_config["token_secret"],
            run_id=run_id,
            timeout=bookstack_config["timeout"],
        )

        # Get metadata for pages
        pages_metadata = get_bookstack_pages_metadata(
            pages=pages_to_export,
            bookstack_host=bookstack_config["host"],
            bookstack_port=bookstack_config["port"],
            token_id=bookstack_config["token_id"],
            token_secret=bookstack_config["token_secret"],
            timeout=bookstack_config["timeout"],
        )

        # Process the data
        enriched_pages = process_bookstack_pages(
            pages=pages_to_export,
            markdown_data=markdown_data,
            pages_metadata=pages_metadata,
        )

        # Verify the enriched data
        assert isinstance(enriched_pages, list)
        if pages_to_export:
            assert len(enriched_pages) == 1
            enriched_page = enriched_pages[0]
            assert enriched_page.external_id is not None
            assert enriched_page.display_name is not None
            assert enriched_page.file_path is not None
            assert os.path.exists(enriched_page.file_path)

            # Verify metadata fields are populated
            assert enriched_page.collection is not None
            assert enriched_page.source is not None
            assert enriched_page.metadata is not None
            assert "page_structure" in enriched_page.metadata
    finally:
        # Cleanup temp directory
        safe_run_id = run_id.replace("/", "_").replace(":", "_")
        temp_dir = os.path.join(
            tempfile.gettempdir(), f"bookstack-ingestion-{safe_run_id}"
        )
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
