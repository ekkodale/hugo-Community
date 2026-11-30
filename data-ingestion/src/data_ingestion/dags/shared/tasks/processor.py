import logging
import os

from airflow.sdk import task, task_group  # type: ignore[import-untyped]
from shared.config import resolve_docling_params
from shared.core.models import DocumentInfo  # Airflow context
from shared.core.models import StoreResult
from shared.core.processor import (
    chunk_documents,
    delete_documents,
    generate_embeddings,
    store_in_qdrant,
)

logger = logging.getLogger(__name__)

# Airflow Task Wrappers
# Guarded behind try/except so core functions can be imported without Airflow.


@task  # type: ignore[misc]
def chunk_embed_store_task(documents: list[DocumentInfo]) -> StoreResult:
    """Task wrapper: Convert, chunk, embed and store documents in a single step.

    Combines chunking, embedding and Qdrant storage into one task so that
    chunk text is never serialised to XCom. Only a small StoreResult
    (just counts) is returned.
    """
    # --- Docling / chunking config ---
    docling_url = os.getenv("DOCLING_SERVER_URL", "http://localhost:5001")
    docling_api_key = os.getenv("DOCLING_API_KEY", "")
    default_timeout = os.getenv("DOCLING_TIMEOUT", "300")
    dag_id = os.getenv("AIRFLOW_CTX_DAG_ID", "")
    timeout_value = default_timeout
    if dag_id == "sharepoint_retrieval":
        timeout_value = os.getenv("SHAREPOINT_DOCLING_TIMEOUT", default_timeout)

    try:
        docling_timeout = float(timeout_value)
    except ValueError:
        logger.warning(
            "Invalid docling timeout '%s'; falling back to 300 seconds",
            timeout_value,
        )
        docling_timeout = 300.0

    try:
        recovery_wait = float(os.getenv("DOCLING_FAILURE_RECOVERY_WAIT", "30"))
    except ValueError:
        recovery_wait = 30.0

    # Optional docling-serve convert options (e.g. remote VLM pipeline).
    # Same JSON format as the OpenWebUI DOCLING_PARAMS variable. A misconfigured
    # value fails the task loudly instead of silently disabling the VLM pipeline.
    docling_params = resolve_docling_params()

    chunks = chunk_documents(
        documents,
        docling_url=docling_url,
        docling_api_key=docling_api_key,
        document_timeout=docling_timeout,
        docling_failure_recovery_wait=recovery_wait,
        docling_params=docling_params,
    )

    # --- Embedding config ---
    litellm_host = os.getenv("LITELLM_HOST", "localhost")
    litellm_port = os.getenv("LITELLM_PORT", "4000")
    litellm_api_key = os.getenv("LITELLM_API_KEY", "")
    model = os.getenv("EMBEDDING_MODEL", "")
    batch_size = int(os.getenv("BATCH_SIZE", "32"))

    try:
        litellm_timeout = float(os.getenv("LITELLM_TIMEOUT", "120"))
    except ValueError:
        litellm_timeout = 120.0

    embedded_chunks = generate_embeddings(
        chunks=chunks,
        model=model,
        litellm_host=litellm_host,
        litellm_port=litellm_port,
        litellm_api_key=litellm_api_key,
        batch_size=batch_size,
        timeout=litellm_timeout,
    )

    # --- Qdrant storage config ---
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    if not qdrant_api_key:
        raise ValueError("QDRANT_API_KEY environment variable is not set")

    qdrant_host: str = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port: str = os.getenv("QDRANT_PORT", "6333")

    try:
        qdrant_timeout = float(os.getenv("QDRANT_TIMEOUT", "300"))
    except ValueError:
        qdrant_timeout = 300.0

    try:
        qdrant_batch_size = int(os.getenv("QDRANT_BATCH_SIZE", "100"))
    except ValueError:
        qdrant_batch_size = 100

    return store_in_qdrant(
        embedded_chunks=embedded_chunks,
        qdrant_api_key=qdrant_api_key,
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
        batch_size=qdrant_batch_size,
        timeout=qdrant_timeout,
    )


@task  # type: ignore[misc]
def delete_documents_task(
    to_delete: list[str],
    to_update: list[DocumentInfo],
) -> int:
    """Task wrapper: Delete Qdrant points by external_id across all collections."""
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    if not qdrant_api_key:
        raise ValueError("QDRANT_API_KEY environment variable is not set")

    qdrant_host: str = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port: str = os.getenv("QDRANT_PORT", "6333")

    return delete_documents(
        to_delete=to_delete,
        to_update=to_update,
        qdrant_api_key=qdrant_api_key,
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
    )


@task_group()
def processor(
    to_delete: list[str] | None = None, to_upsert: list[DocumentInfo] | None = None
) -> None:
    """Task group: delete → chunk+embed+store for a list of DocumentInfo objects.

    Deletion runs first and is not a data dependency of the ingestion pipeline,
    but the ingestion pipeline is ordered after deletion via an explicit dependency.
    Chunking, embedding and storing are combined in a single task to avoid
    serialising large chunk payloads through XCom.
    """
    delete_result = delete_documents_task(
        to_delete=to_delete or [], to_update=to_upsert or []
    )

    ingest_result = chunk_embed_store_task(to_upsert or [])

    delete_result >> ingest_result  # type: ignore[operator]
