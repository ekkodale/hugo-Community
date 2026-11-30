import logging
import os
import tempfile
from datetime import UTC, datetime
from typing import Any

import requests
from shared.config import get_qdrant_collection
from shared.core.models import (
    BookstackPagesResult,
    DocumentInfo,
    DocumentMetadata,
    MarkdownDict,
    Page,
)
from shared.core.utils import cleanup_temp_dir, validate_markdown
from qdrant_client import QdrantClient, models

logger = logging.getLogger(__name__)

# Constants
BOOKSTACK_TEMP_DIR_PREFIX = "bookstack-ingestion-"

# Singleton cache for BookStack configuration
_bookstack_config_cache: dict[str, Any] | None = None


def get_bookstack_config() -> dict[str, Any]:
    """Get BookStack configuration from environment variables (cached singleton).

    Returns:
        Dictionary with bookstack_host, bookstack_port, bookstack_url,
        token_id, token_secret, timeout

    Raises:
        ValueError: If required environment variables are not set
    """
    global _bookstack_config_cache

    if _bookstack_config_cache is not None:
        return _bookstack_config_cache

    token_id = os.getenv("BOOKSTACK_API_TOKEN_ID")
    token_secret = os.getenv("BOOKSTACK_API_TOKEN_SECRET")

    if not token_id:
        raise ValueError("BOOKSTACK_API_TOKEN_ID environment variable is not set")
    if not token_secret:
        raise ValueError("BOOKSTACK_API_TOKEN_SECRET environment variable is not set")

    bookstack_host = os.getenv("BOOKSTACK_EXTERNAL_HOST", "local-bookstack")
    bookstack_port = int(os.getenv("BOOKSTACK_EXTERNAL_PORT", "80"))
    default_url = f"http://{bookstack_host}:{bookstack_port}"
    bookstack_url = os.getenv("BOOKSTACK_APP_URL", default_url).rstrip("/")

    _bookstack_config_cache = {
        "bookstack_host": bookstack_host,
        "bookstack_port": bookstack_port,
        "bookstack_url": bookstack_url,
        "token_id": token_id,
        "token_secret": token_secret,
        "timeout": int(os.getenv("BOOKSTACK_API_TIMEOUT", "30")),
    }

    return _bookstack_config_cache


def get_bookstack_pages(
    bookstack_host: str,
    bookstack_port: int,
    token_id: str,
    token_secret: str,
    last_updated_after: datetime | str | None = None,
    timeout: int = 30,
) -> BookstackPagesResult:
    """Retrieve pages from BookStack API, returning both the full set and a filtered subset.

    Makes a single API call to BookStack and splits the result into:

    * ``all_pages`` — every page currently in BookStack (unfiltered), used to
      detect which pages have been deleted by comparing against Qdrant.
    * ``updated_pages`` — pages updated at or after *last_updated_after*, used as
      the ingestion (upsert) payload for the current run.

    Args:
        bookstack_host: Hostname or IP address of BookStack API
        bookstack_port: Port number of BookStack API
        token_id: BookStack API token ID
        token_secret: BookStack API token secret
        last_updated_after: Only include pages in ``updated_pages`` that were
            updated at or after this date (default: datetime.min — all pages).
            Accepts both ``datetime`` objects and ISO-format strings.
        timeout: Request timeout in seconds (default: 30)

    Returns:
        :class:`~tasks.models.BookstackPagesResult` with ``all_pages`` and
        ``updated_pages``.

    Raises:
        requests.RequestException: If the API request fails
    """
    # Defensive: XCom may deserialise datetime as ISO string
    if isinstance(last_updated_after, str):
        last_updated_after = datetime.fromisoformat(last_updated_after)
    if last_updated_after is not None and last_updated_after.tzinfo is None:
        last_updated_after = last_updated_after.replace(tzinfo=UTC)
    if last_updated_after is None:
        last_updated_after = datetime.min.replace(tzinfo=UTC)

    api_url = f"http://{bookstack_host}:{bookstack_port}/api/pages"
    headers = {
        "Authorization": f"Token {token_id}:{token_secret}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.get(api_url, headers=headers, timeout=timeout)
        response.raise_for_status()

        data = response.json()
        pages_data = data.get("data", [])

        all_pages: list[int] = []
        updated_pages: list[Page] = []
        missing_updated_at_ids = []

        for page_dict in pages_data:
            updated_at_str = page_dict.get("updated_at")

            if not updated_at_str:
                page_id = page_dict.get("id")
                if page_id is not None:
                    missing_updated_at_ids.append(page_id)
                continue

            page = Page.model_validate(page_dict)
            all_pages.append(page.id)

            updated_at = datetime.fromisoformat(updated_at_str.replace("Z", "+00:00"))
            if updated_at >= last_updated_after:
                updated_pages.append(page)

        if missing_updated_at_ids:
            logger.warning(
                f"Found {len(missing_updated_at_ids)} pages without updated_at field. "
                f"Page IDs: {missing_updated_at_ids}"
            )

        logger.info(
            f"Retrieved {len(all_pages)} total pages from BookStack; "
            f"{len(updated_pages)} updated after {last_updated_after}"
        )
        return BookstackPagesResult(all_pages=all_pages, updated_pages=updated_pages)

    except requests.exceptions.Timeout:
        logger.error(f"Request to {api_url} timed out after {timeout} seconds")
        raise
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to retrieve pages from BookStack: {e}")
        raise
    except (KeyError, ValueError) as e:
        logger.error(f"Failed to parse BookStack API response: {e}")
        raise


def _get_bookstack_chapters(
    bookstack_host: str,
    bookstack_port: int,
    token_id: str,
    token_secret: str,
    timeout: int = 30,
) -> dict[int, str]:
    """Retrieve all chapters from BookStack API and create a mapping of page_id to chapter_slug.

    Args:
        bookstack_host: Hostname or IP address of BookStack API
        bookstack_port: Port number of BookStack API
        token_id: BookStack API token ID
        token_secret: BookStack API token secret
        timeout: Request timeout in seconds (default: 30)

    Returns:
        Dictionary mapping page_id to chapter_slug

    Raises:
        requests.RequestException: If the API request fails
    """
    api_url = f"http://{bookstack_host}:{bookstack_port}/api/chapters"
    headers = {
        "Authorization": f"Token {token_id}:{token_secret}",
        "Content-Type": "application/json",
    }

    try:
        # Get list of all chapters
        response = requests.get(api_url, headers=headers, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        chapters_data = data.get("data", [])

        # Map page_id to chapter_slug
        page_to_chapter: dict[int, str] = {}

        # Get detailed info for each chapter
        for chapter_summary in chapters_data:
            chapter_id = chapter_summary.get("id")
            if not chapter_id:
                continue

            # Get detailed chapter info including pages
            detail_url = f"{api_url}/{chapter_id}"
            detail_response = requests.get(detail_url, headers=headers, timeout=timeout)
            detail_response.raise_for_status()
            chapter_detail = detail_response.json()

            chapter_slug = chapter_detail.get("slug", "")
            pages_in_chapter = chapter_detail.get("pages", [])

            # Map each page in this chapter
            for page_info in pages_in_chapter:
                page_id = page_info.get("id")
                if not page_id:
                    continue
                page_to_chapter[page_id] = chapter_slug

        logger.info(f"Mapped {len(page_to_chapter)} pages to their chapters")
        return page_to_chapter

    except requests.exceptions.Timeout:
        logger.error(f"Request to {api_url} timed out after {timeout} seconds")
        raise
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to retrieve chapters from BookStack: {e}")
        raise


def get_bookstack_pages_metadata(
    pages: list[Page],
    bookstack_host: str,
    bookstack_port: int,
    token_id: str,
    token_secret: str,
    timeout: int = 30,
    bookstack_url: str | None = None,
) -> list[DocumentMetadata]:
    """Get metadata for BookStack pages including source URL, collection, and page structure.

    Args:
        pages: List of Page objects from get_bookstack_pages
        bookstack_host: Hostname or IP address of BookStack API
        bookstack_port: Port number of BookStack API
        token_id: BookStack API token ID
        token_secret: BookStack API token secret
        timeout: Request timeout in seconds (default: 30)
        bookstack_url: External base URL for user-facing source links.
            Defaults to ``http://bookstack_host:bookstack_port``.

    Returns:
        List of DocumentMetadata objects

    Raises:
        requests.RequestException: If the API request fails
    """
    # Get chapter mapping for page structure metadata
    page_to_chapter = _get_bookstack_chapters(
        bookstack_host=bookstack_host,
        bookstack_port=bookstack_port,
        token_id=token_id,
        token_secret=token_secret,
        timeout=timeout,
    )

    metadata_list: list[DocumentMetadata] = []

    base_url = (
        bookstack_url.rstrip("/")
        if bookstack_url
        else f"http://{bookstack_host}:{bookstack_port}"
    )

    collection = get_qdrant_collection()

    for page in pages:
        # Get Source: base_url + /books/ + book_slug + /page/ + page_slug
        source = f"{base_url}/books/{page.book_slug}/page/{page.slug}"

        # Get Page Structure: book_slug/chapter_slug/page_slug or book_slug/page_slug
        if page.id in page_to_chapter:
            chapter_slug = page_to_chapter[page.id]
            page_structure = f"{page.book_slug}/{chapter_slug}/{page.slug}"
        else:
            # Page is not in a chapter
            page_structure = f"{page.book_slug}/{page.slug}"

        # Create DocumentMetadata object
        doc_metadata = DocumentMetadata(
            source=source,
            collection=collection,
            page_structure=page_structure,
        )
        metadata_list.append(doc_metadata)

    logger.info(f"Created metadata for {len(metadata_list)} pages")
    return metadata_list


def get_bookstack_pages_markdown(
    pages: list[Page],
    bookstack_host: str,
    bookstack_port: int,
    token_id: str,
    token_secret: str,
    run_id: str,
    timeout: int = 30,
) -> list[MarkdownDict]:
    """Export markdown for each page from BookStack and save to temp files.

    Args:
        pages: List of Page objects from get_bookstack_pages
        bookstack_host: Hostname or IP address of BookStack API
        bookstack_port: Port number of BookStack API
        token_id: BookStack API token ID
        token_secret: BookStack API token secret
        run_id: Airflow DAG run ID (used for temp directory naming)
        timeout: Request timeout in seconds (default: 30)

    Returns:
        List of MarkdownDict objects with page_id and file_path to temporary markdown files

    Raises:
        requests.RequestException: If the API request fails
    """
    headers = {
        "Authorization": f"Token {token_id}:{token_secret}",
        "Content-Type": "application/json",
    }

    exported_pages: list[MarkdownDict] = []

    # Create a predictable temporary directory based on run_id
    # This allows cleanup task to know where to clean without passing temp_dir
    safe_run_id = run_id.replace("/", "_").replace(":", "_")
    temp_dir = os.path.join(
        tempfile.gettempdir(), f"{BOOKSTACK_TEMP_DIR_PREFIX}{safe_run_id}"
    )
    os.makedirs(temp_dir, exist_ok=True)

    for page in pages:
        page_id = page.id

        export_url = (
            f"http://{bookstack_host}:{bookstack_port}/api/pages/{page_id}"
            f"/export/markdown"
        )
        try:
            response = requests.get(export_url, headers=headers, timeout=timeout)
            response.raise_for_status()

            # The response is plain text markdown
            markdown_content = response.text
            if not validate_markdown(markdown_content, str(page_id)):
                logger.info(f"Page {page_id} is not a valid markdown file")
                continue

            # Create a file in the temp directory
            page_slug = page.slug.replace("/", "_").replace(" ", "_").replace("-", "_")
            file_path = os.path.join(temp_dir, f"{page_id}_{page_slug}.md")

            with open(file_path, "w", encoding="utf-8") as f:
                f.write(markdown_content)

            exported_pages.append(MarkdownDict(page_id=page_id, file_path=file_path))
            logger.debug(f"Exported markdown for page {page_id} to {file_path}")

        except requests.exceptions.Timeout:
            logger.error(f"Request to {export_url} timed out after {timeout} seconds")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to export markdown for page {page_id}: {e}")
            raise

    logger.info(f"Exported markdown for {len(exported_pages)} pages to {temp_dir}")
    return exported_pages


def process_bookstack_pages(
    pages: list[Page],
    markdown_data: list[MarkdownDict],
    pages_metadata: list[DocumentMetadata],
) -> list[DocumentInfo]:
    """Combine page metadata with their exported markdown file paths.

    Args:
        pages: List of Page objects from get_bookstack_pages
        markdown_data: List of MarkdownDict objects from get_bookstack_pages_markdown
        pages_metadata: List of DocumentMetadata objects from get_bookstack_pages_metadata

    Returns:
        List of DocumentInfo objects with external_id, display_name, and file_path populated.

    Raises:
        ValueError: If filepath_map does not contain required page id
    """
    # Create mapping of page_id to filepath
    filepath_map = {item.page_id: item.file_path for item in markdown_data}

    # Create mapping of page index to metadata (assuming same order as pages list)
    metadata_map = {pages[i].id: pages_metadata[i] for i in range(len(pages))}

    # Enrich page objects with filepath and create DocumentInfo objects
    enriched_pages = []
    for page in pages:
        page_id = page.id

        if page_id not in filepath_map:
            raise ValueError(f"filepath_map does not contain page_id '{page_id}'")

        if page_id not in metadata_map:
            raise ValueError(f"metadata_map does not contain page_id '{page_id}'")

        filename = os.path.splitext(os.path.basename(filepath_map[page_id]))[0]
        page_metadata = metadata_map[page_id]

        doc_info = DocumentInfo(
            file_path=filepath_map[page_id],
            external_id="bookstack_" + str(page_id),
            filename=filename,
            display_name=page.name,
            collection=page_metadata.collection,
            source=page_metadata.source,
            metadata={"page_structure": page_metadata.page_structure},
        )
        enriched_pages.append(doc_info)

    logger.info(f"Processed {len(enriched_pages)} pages with markdown files")
    return enriched_pages


def cleanup_bookstack_temp_dir(run_id: str) -> None:
    """Remove temporary directory created during markdown export.

    Args:
        run_id: Airflow DAG run ID used to determine which temp directory to clean up.
    """
    cleanup_temp_dir(BOOKSTACK_TEMP_DIR_PREFIX, run_id)


def get_deleted_external_ids(
    page_ids: list[int],
    qdrant_api_key: str,
    qdrant_host: str = "localhost",
    qdrant_port: str = "6333",
) -> list[str]:
    """Return external_ids stored in Qdrant that are no longer present in BookStack.

    Scrolls every Qdrant collection for points whose ``external_id`` starts with
    ``"bookstack_"`` and compares them against the current set of page IDs returned
    by the BookStack API.  Any external_id that exists in Qdrant but whose
    corresponding page ID is absent from *page_ids* was deleted in BookStack and
    should also be removed from Qdrant.

    Args:
        page_ids: IDs of every page currently in BookStack (unfiltered).
        qdrant_api_key: API key for Qdrant.
        qdrant_host: Host of Qdrant service.
        qdrant_port: Port of Qdrant service.

    Returns:
        List of external_id strings to be deleted from Qdrant.
    """
    current_ids: set[str] = {f"bookstack_{pid}" for pid in page_ids}

    client = QdrantClient(
        url=f"http://{qdrant_host}:{qdrant_port}",
        api_key=qdrant_api_key,
        check_compatibility=False,
    )

    try:
        collections = [c.name for c in client.get_collections().collections]
        if not collections:
            logger.info("No Qdrant collections found — nothing to delete")
            return []

        qdrant_bookstack_ids: set[str] = set()

        # Constants for pagination safety
        MAX_ITERATIONS = 10000  # Backstop: allows up to 10M records per collection

        for collection in collections:
            offset = None
            seen_offsets: set[str] = set()
            iteration = 0

            while True:
                # Safety check: detect circular pagination
                if offset is not None:
                    offset_str = str(offset)
                    if offset_str in seen_offsets:
                        logger.error(
                            f"Circular pagination detected in collection '{collection}' at offset {offset}"
                        )
                        break
                    seen_offsets.add(offset_str)

                # Safety check: backstop iteration limit
                iteration += 1
                if iteration > MAX_ITERATIONS:
                    logger.error(
                        f"Maximum iterations ({MAX_ITERATIONS}) exceeded for collection '{collection}'. "
                        f"Processed {len(qdrant_bookstack_ids)} external_ids so far."
                    )
                    break

                # Fetch next page
                results, offset = client.scroll(
                    collection_name=collection,
                    scroll_filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="external_id",
                                match=models.MatchText(text="bookstack_"),
                            )
                        ]
                    ),
                    limit=1000,
                    offset=offset,
                    with_payload=["external_id"],
                )

                # Safety check: empty results with continuation
                if len(results) == 0 and offset is not None:
                    logger.warning(
                        f"Empty results but pagination continues in collection '{collection}'. "
                        "This indicates an API inconsistency. Stopping pagination."
                    )
                    break

                # Process results
                qdrant_bookstack_ids.update(
                    point.payload["external_id"]
                    for point in results
                    if point.payload and "external_id" in point.payload
                )

                # Normal termination: no more pages
                if offset is None:
                    break

            # Log progress for large collections
            if iteration > 100:
                logger.info(
                    f"Collection '{collection}' required {iteration} iterations "
                    f"to scroll through all matching points"
                )

        deleted_ids = list(qdrant_bookstack_ids - current_ids)
        logger.info(
            f"Found {len(deleted_ids)} external_id(s) in Qdrant with no matching BookStack page"
        )
        return deleted_ids
    finally:
        client.close()
