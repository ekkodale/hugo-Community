"""
Simple SharePoint document retrieval DAG (v1).

Retrieves all supported documents from a single SharePoint document library
via Microsoft Graph and ingests them into Qdrant via the shared Processor task group.

Configure via environment variables:
- SHAREPOINT_TENANT_ID:        Azure Entra ID directory (tenant) ID
- SHAREPOINT_CLIENT_ID:        App registration client ID
- SHAREPOINT_CLIENT_SECRET:    App registration client secret
- SHAREPOINT_SITE_URL:         e.g. https://contoso.sharepoint.com/sites/MySite
- SHAREPOINT_DRIVE_ID:         Optional explicit drive ID (default: site default drive)
- QDRANT_COLLECTION:           Shared target Qdrant collection for all sources (default: hugo-knowledge)
- SHAREPOINT_API_TIMEOUT:      Listing / auth timeout in seconds (default: 30)
- SHAREPOINT_DOWNLOAD_TIMEOUT: Per-download timeout in seconds (default: 120)
- SHAREPOINT_REQUIRE_ALLOW_INGESTION: When "true", ingest only files whose AllowIngestion column is set (default: false)
- SHAREPOINT_METADATA_COLUMNS: Custom library columns to store as metadata; empty (default) ingests all custom columns, or set a comma-separated allow-list of internal names
"""

from __future__ import annotations

from datetime import datetime

from airflow import DAG  # type: ignore[import-untyped]
from shared.config import default_args
from shared.tasks.context_handlers import get_last_updated_after
from shared.tasks.processor import processor
from modules.sharepoint.task import (
    cleanup_temp_dir_task,
    download_sharepoint_files_task,
    extract_all_ids_task,
    extract_updated_files_task,
    get_deleted_ids_task,
    get_sharepoint_files_task,
    get_sharepoint_oauth_token_task,
)

dag = DAG(
    dag_id="sharepoint_retrieval",
    default_args=default_args,
    description="Retrieve documents from a SharePoint site via Microsoft Graph",
    schedule="30 2 * * *",  # 2:30 AM UTC
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["ingestion", "sharepoint"],
)  # type: ignore[call-arg]

with dag:
    """SharePoint Pipeline (v1)
    - authenticates against Microsoft Graph
    - enumerates all supported files in the configured site/drive
    - downloads files updated since the last successful run
    - chunks, embeds, and stores documents in Qdrant via the shared Processor
    """

    last_updated_after = get_last_updated_after()
    token = get_sharepoint_oauth_token_task()

    files_result = get_sharepoint_files_task(token, last_updated_after)
    all_ids = extract_all_ids_task(files_result)
    updated_files = extract_updated_files_task(files_result)
    deleted_ids = get_deleted_ids_task(all_ids)

    documents = download_sharepoint_files_task(updated_files)

    process_result = processor(to_delete=deleted_ids, to_upsert=documents)

    process_result >> cleanup_temp_dir_task()


if __name__ == "__main__":
    dag.test()
