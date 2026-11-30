import logging
from datetime import UTC, datetime
from pathlib import Path

from shared.core.models import DocumentInfo

logger = logging.getLogger(__name__)


def read_markdown_files(
    file_path: str,
    collection: str = "default_collection",
    source: str = "unknown",
) -> list[DocumentInfo]:
    """Read all markdown files from source directory.

    This is the implementation that can be tested directly.

    Args:
        file_path: Path to the directory containing markdown files.
        collection: Qdrant collection name to assign to every document.
        source: Source identifier (e.g. a base URL) to assign to every document.

    Returns:
        List of :class:`~tasks.models.DocumentInfo` objects.
    """
    path = Path(file_path)

    if not path.exists():
        logger.warning(f"Source path does not exist: {file_path}")
        return []

    documents: list[DocumentInfo] = []
    run_timestamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%S")
    for md_file in path.glob("**/*.md"):
        documents.append(
            DocumentInfo(
                file_path=str(md_file),
                external_id=f"{md_file.stem}_{run_timestamp}",
                filename=md_file.name,
                display_name=md_file.stem.replace("-", " ").replace("_", " ").title(),
                collection=collection,
                source=source,
            )
        )

    logger.info(f"Total documents found: {len(documents)}")
    return documents
