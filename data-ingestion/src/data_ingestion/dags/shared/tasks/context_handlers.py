import logging
from datetime import UTC, datetime
from typing import Any

from airflow.sdk import task

logger = logging.getLogger(__name__)


@task  # type: ignore[misc]
def get_last_updated_after(**context: Any) -> datetime | None:  # type: ignore[misc]
    """Determine last_updated_after timestamp for incremental sync.

    Priority:
    1. Manual config from DAG trigger (params.last_updated_after)
    2. Previous successful execution date (for scheduled runs)
    3. None (fetch all pages)

    Args:
        **context: Airflow context containing params and execution dates

    Returns:
        datetime | None: Timestamp to use for filtering, or None to fetch all
    """
    # Check for manual override via DAG Run config
    params = context.get("params", {})
    last_updated_after_str = params.get("last_updated_after")

    if last_updated_after_str:
        # Manual trigger with config
        last_updated_after = datetime.fromisoformat(last_updated_after_str)
        # Ensure timezone-aware (assume UTC if not specified)
        if last_updated_after.tzinfo is None:
            last_updated_after = last_updated_after.replace(tzinfo=UTC)
        logger.info(
            f"Using manual last_updated_after: {last_updated_after.isoformat()}"
        )
        return last_updated_after

    # Scheduled run: use previous successful execution
    last_updated_after = context.get("prev_start_date_success")

    if last_updated_after:
        logger.info(f"Using prev_start_date_success: {last_updated_after}")
        return datetime.fromisoformat(str(last_updated_after))
    else:
        logger.info("No previous execution found, fetching all pages")

    return None
