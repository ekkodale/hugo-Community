"""Airflow task wrappers for SharePoint content retrieval."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import Any

from airflow.sdk import task
from shared.core.models import DocumentInfo
from modules.sharepoint.core.models import SharePointFile, SharePointFilesResult
from modules.sharepoint.core.retriever import (
    cleanup_sharepoint_temp_dir,
    download_sharepoint_files,
    get_deleted_external_ids,
    get_sharepoint_config,
    get_sharepoint_files,
    get_sharepoint_oauth_token,
)

logger = logging.getLogger(__name__)


@task  # type: ignore[misc]
def get_sharepoint_oauth_token_task() -> str:
    """Get a Microsoft Graph access token (Airflow task wrapper)."""
    config = get_sharepoint_config()
    return get_sharepoint_oauth_token(
        tenant_id=config.tenant_id,
        client_id=config.client_id,
        client_secret=config.client_secret,
        timeout=config.timeout,
    )


@task  # type: ignore[misc]
def get_sharepoint_files_task(
    bearer_token: str,
    last_updated_after: datetime | str | None = None,
) -> SharePointFilesResult:
    """Enumerate SharePoint files (Airflow task wrapper).

    Accepts ``last_updated_after`` as a ``datetime`` or an ISO 8601 string
    because Airflow XCom may deserialise datetime values as strings depending
    on the configured XCom backend.
    """
    # Normalise XCom-delivered strings before passing to the core function.
    if isinstance(last_updated_after, str):
        last_updated_after = datetime.fromisoformat(last_updated_after)
    if last_updated_after is not None and last_updated_after.tzinfo is None:
        last_updated_after = last_updated_after.replace(tzinfo=UTC)

    config = get_sharepoint_config()
    return get_sharepoint_files(
        site_url=config.site_url,
        bearer_token=bearer_token,
        drive_id=config.drive_id,
        last_updated_after=last_updated_after,
        timeout=config.timeout,
        require_allow_ingestion=config.require_allow_ingestion,
        metadata_columns=config.metadata_columns,
    )


@task  # type: ignore[misc]
def extract_all_ids_task(result: SharePointFilesResult) -> list[str]:
    """Extract all SharePoint file IDs from a SharePointFilesResult."""
    return result.all_ids


@task  # type: ignore[misc]
def extract_updated_files_task(result: SharePointFilesResult) -> list[SharePointFile]:
    """Extract updated SharePoint files from a SharePointFilesResult."""
    return result.updated_files


@task  # type: ignore[misc]
def get_deleted_ids_task(all_ids: list[str]) -> list[str]:
    """Return external_ids in Qdrant that no longer exist in SharePoint."""
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    if not qdrant_api_key:
        raise ValueError("QDRANT_API_KEY environment variable is not set")

    qdrant_host: str = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port: str = os.getenv("QDRANT_PORT", "6333")

    return get_deleted_external_ids(
        all_ids=all_ids,
        qdrant_api_key=qdrant_api_key,
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
    )


@task  # type: ignore[misc]
def download_sharepoint_files_task(
    files: list[SharePointFile],
    **context: Any,  # type: ignore[misc]
) -> list[DocumentInfo]:
    """Download SharePoint files and produce DocumentInfo objects."""
    config = get_sharepoint_config()
    run_id = context["dag_run"].run_id

    # Download timeout independent from the listing/auth timeout.
    download_timeout = int(os.getenv("SHAREPOINT_DOWNLOAD_TIMEOUT", "120"))

    return download_sharepoint_files(
        files=files,
        run_id=run_id,
        collection=config.collection,
        site_url=config.site_url,
        timeout=download_timeout,
    )


@task  # type: ignore[misc]
def cleanup_temp_dir_task(**context: Any) -> None:  # type: ignore[misc]
    """Remove the temporary download directory for this run."""
    run_id = context["dag_run"].run_id
    cleanup_sharepoint_temp_dir(run_id)
