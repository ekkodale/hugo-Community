import logging

from airflow.models import Variable  # type: ignore[import-untyped]
from airflow.sdk import task  # type: ignore[import-untyped]
from shared.config import DEFAULT_CONFIG, get_qdrant_collection
from shared.core.models import DocumentInfo
from modules.local.core.read_files import read_markdown_files

logger = logging.getLogger(__name__)

# Airflow Task Wrapper
# Guarded behind try/except so read_markdown_files can be imported without Airflow.


@task  # type: ignore[misc]
def read_markdown_files_task() -> list[DocumentInfo]:
    """Read all markdown files from source directory (Airflow task wrapper)."""
    source_path: str = Variable.get(
        "markdown_source_path",
        default_var=DEFAULT_CONFIG["markdown_source_path"],
    )
    collection: str = get_qdrant_collection()
    source: str = Variable.get("ingestion_source", default_var="unknown")

    return read_markdown_files(
        file_path=source_path,
        collection=collection,
        source=source,
    )
