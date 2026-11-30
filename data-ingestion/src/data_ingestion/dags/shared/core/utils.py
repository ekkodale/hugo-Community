import logging
import os
import shutil
import tempfile

logger = logging.getLogger(__name__)


def validate_markdown(markdown_content: str, page_id: str) -> bool:
    """Validate that markdown content is non-empty.

    Args:
        markdown_content: The markdown content to validate
        page_id: The page ID for error reporting

    Returns:
        True if valid, False otherwise
    """
    if not markdown_content or not markdown_content.strip():
        logger.warning(
            f"Markdown content for page {page_id} is empty or contains only whitespace, skipping"
        )
        return False
    return True


def cleanup_temp_dir(prefix: str, run_id: str) -> None:
    """Remove temporary directory created during markdown export.

    Args:
        prefix: Prefix of Temp Dir
        run_id: Airflow DAG run ID used to determine which temp directory to clean up.
    """
    safe_run_id = run_id.replace("/", "_").replace(":", "_")
    temp_dir = os.path.join(tempfile.gettempdir(), f"{prefix}{safe_run_id}")

    if not os.path.exists(temp_dir):
        logger.warning(f"Temp directory {temp_dir} does not exist, skipping cleanup")
        return

    try:
        shutil.rmtree(temp_dir)
        logger.info(f"Successfully removed temporary directory: {temp_dir}")
    except Exception as e:
        logger.error(f"Failed to remove temporary directory {temp_dir}: {e}")
