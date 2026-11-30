"""
Simple Markdown to Qdrant Vector Storage DAG.
Generates embeddings using LiteLLM.

Configure via Airflow Variables:
- markdown_source_path: Path to markdown files
- embedding_model: Model name for embeddings

The target collection is set via the shared QDRANT_COLLECTION environment
variable (default: hugo-knowledge), the same as every other pipeline.
"""

from __future__ import annotations

from datetime import datetime

from airflow import DAG  # type: ignore[import-untyped]
from shared.config import default_args
from shared.tasks.processor import processor
from modules.local.task import read_markdown_files_task

dag = DAG(
    dag_id="markdown_to_qdrant",
    default_args=default_args,
    description="Ingest markdown files into Qdrant vector storage",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["ingestion", "qdrant", "markdown"],
)  # type: ignore[call-arg]

with dag:
    # DAG flow
    docs = read_markdown_files_task()
    processor(to_upsert=docs)

if __name__ == "__main__":
    dag.test()
