"""
Simple BookStack Books Retrieval DAG.
Retrieves all books from BookStack API.

Configure via Airflow Variables:
- bookstack_external_host: BookStack API hostname (default: local-bookstack)
- bookstack_external_port: BookStack API port (default: 80)
- bookstack_token_id: BookStack API token ID
- bookstack_token_secret: BookStack API token secret
"""

from __future__ import annotations

from datetime import datetime

from airflow import DAG  # type: ignore[import-untyped]
from shared.config import default_args
from modules.bookstack.task import (
    cleanup_temp_dir_task,
    extract_all_page_ids_task,
    extract_updated_pages_task,
    get_bookstack_pages_markdown_task,
    get_bookstack_pages_metadata_task,
    get_bookstack_pages_task,
    get_deleted_external_ids_task,
    process_bookstack_pages_task,
)
from shared.tasks.context_handlers import get_last_updated_after
from shared.tasks.processor import processor

dag = DAG(
    dag_id="bookstack_retrieval",
    default_args=default_args,
    description="Retrieve all pages from BookStack API",
    schedule="0 1 * * *",  # cron expression for 1 AM UTC
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["ingestion", "bookstack"],
)  # type: ignore[call-arg]

with dag:
    """Bookstack Pipeline
    - retrieves and enriches pages from Bookstack
    - chunks, embeds, and stores documents in vector database
    """

    # Determine sync timestamp
    last_updated_after = get_last_updated_after()

    # Single BookStack API call — returns all page IDs and the filtered updated subset
    pages_result = get_bookstack_pages_task(last_updated_after)
    all_page_ids = extract_all_page_ids_task(pages_result)
    updated_pages = extract_updated_pages_task(pages_result)
    deleted_ids = get_deleted_external_ids_task(all_page_ids)

    # Main ingestion pipeline — only pages updated since last run
    pages_metadata = get_bookstack_pages_metadata_task(updated_pages)
    markdown_data = get_bookstack_pages_markdown_task(updated_pages)
    enriched_pages = process_bookstack_pages_task(
        pages=updated_pages,
        markdown_data=markdown_data,
        pages_metadata=pages_metadata,
    )

    process_result = processor(to_delete=deleted_ids, to_upsert=enriched_pages)

    # Cleanup temp directory after processor completes
    # cleanup_temp_dir_task uses run_id from context to find the temp directory
    process_result >> cleanup_temp_dir_task()

if __name__ == "__main__":
    dag.test()
