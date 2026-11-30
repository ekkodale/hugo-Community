import logging
import os
from datetime import datetime
from typing import Any

from airflow.sdk import task
from modules.bookstack.core.retriever import (
    cleanup_bookstack_temp_dir,
    get_bookstack_config,
    get_bookstack_pages,
    get_bookstack_pages_markdown,
    get_bookstack_pages_metadata,
    get_deleted_external_ids,
    process_bookstack_pages,
)
from shared.core.models import (
    BookstackPagesResult,
    DocumentInfo,
    DocumentMetadata,
    MarkdownDict,
    Page,
)

logger = logging.getLogger(__name__)

# Airflow Task Wrappers


@task  # type: ignore[misc]
def get_bookstack_pages_task(
    last_updated_after: datetime | None = None,
) -> BookstackPagesResult:
    """Retrieve all pages from BookStack API (Airflow task wrapper)."""
    config = get_bookstack_config()

    return get_bookstack_pages(
        bookstack_host=config["bookstack_host"],
        bookstack_port=config["bookstack_port"],
        token_id=config["token_id"],
        token_secret=config["token_secret"],
        last_updated_after=last_updated_after,
        timeout=config["timeout"],
    )


@task  # type: ignore[misc]
def extract_all_page_ids_task(result: BookstackPagesResult) -> list[int]:
    """Extract all BookStack page IDs from a BookstackPagesResult (Airflow task wrapper)."""
    return result.all_pages


@task  # type: ignore[misc]
def extract_updated_pages_task(result: BookstackPagesResult) -> list[Page]:
    """Extract updated pages from a BookstackPagesResult (Airflow task wrapper)."""
    return result.updated_pages


@task  # type: ignore[misc]
def get_deleted_external_ids_task(page_ids: list[int]) -> list[str]:
    """Return external_ids in Qdrant no longer present in BookStack (Airflow task wrapper)."""
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    if not qdrant_api_key:
        raise ValueError("QDRANT_API_KEY environment variable is not set")

    qdrant_host: str = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port: str = os.getenv("QDRANT_PORT", "6333")

    return get_deleted_external_ids(
        page_ids=page_ids,
        qdrant_api_key=qdrant_api_key,
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
    )


@task  # type: ignore[misc]
def get_bookstack_pages_metadata_task(pages: list[Page]) -> list[DocumentMetadata]:
    """Retrieve metadata for BookStack pages (Airflow task wrapper)."""
    config = get_bookstack_config()

    return get_bookstack_pages_metadata(
        pages=pages,
        bookstack_host=config["bookstack_host"],
        bookstack_port=config["bookstack_port"],
        token_id=config["token_id"],
        token_secret=config["token_secret"],
        timeout=config["timeout"],
        bookstack_url=config["bookstack_url"],
    )


@task  # type: ignore[misc]
def get_bookstack_pages_markdown_task(
    pages: list[Page], **context: Any
) -> list[MarkdownDict]:  # type: ignore[misc]
    """Retrieve markdown for each page from BookStack (Airflow task wrapper)."""
    config = get_bookstack_config()
    run_id = context["dag_run"].run_id

    return get_bookstack_pages_markdown(
        pages=pages,
        bookstack_host=config["bookstack_host"],
        bookstack_port=config["bookstack_port"],
        token_id=config["token_id"],
        token_secret=config["token_secret"],
        run_id=run_id,
        timeout=config["timeout"],
    )


@task  # type: ignore[misc]
def process_bookstack_pages_task(
    pages: list[Page],
    markdown_data: list[MarkdownDict],
    pages_metadata: list[DocumentMetadata],
) -> list[DocumentInfo]:
    """Process BookStack pages and their corresponding markdown files (Airflow task wrapper)."""
    return process_bookstack_pages(
        pages=pages,
        markdown_data=markdown_data,
        pages_metadata=pages_metadata,
    )


@task  # type: ignore[misc]
def cleanup_temp_dir_task(**context: Any) -> None:  # type: ignore[misc]
    """Remove temporary directory created during markdown export (Airflow task wrapper).

    Uses the run_id from context to determine which temp directory to clean up.
    """
    run_id = context["dag_run"].run_id
    cleanup_bookstack_temp_dir(run_id)
