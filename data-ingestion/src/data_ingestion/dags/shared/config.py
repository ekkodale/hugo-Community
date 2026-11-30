import json
import os
from datetime import timedelta

QDRANT_COLLECTION_DEFAULT = "hugo-knowledge"


def get_qdrant_collection() -> str:
    """Return the one Qdrant collection every pipeline writes into.

    Resolved from the ``QDRANT_COLLECTION`` environment variable, defaulting to
    ``hugo-knowledge``. This is the only collection knob; per-source collection
    variables have been removed.
    """
    return os.getenv("QDRANT_COLLECTION", QDRANT_COLLECTION_DEFAULT)


def resolve_docling_params() -> dict:
    """Parse the optional ``DOCLING_PARAMS`` env var (same format as OpenWebUI).

    Used to forward docling-serve convert options such as the remote VLM
    pipeline. A misconfigured value must fail **loudly** rather than silently
    disabling the VLM pipeline, so an operator notices immediately instead of
    the ingestion running for days on the default pipeline.

    Returns:
        The parsed parameters as a dict. An empty dict when the variable is
        unset or empty (standard pipeline without VLM).

    Raises:
        ValueError: If ``DOCLING_PARAMS`` is set but is not parseable JSON, or
            parses to something other than a JSON object.
    """
    raw = os.getenv("DOCLING_PARAMS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        # Do not echo the raw value: it may carry secrets (e.g. API tokens).
        raise ValueError(
            f"DOCLING_PARAMS is set but is not valid JSON: {exc}. "
            "Fix the value or unset it to use the standard pipeline."
        ) from exc
    if not isinstance(parsed, dict):
        raise ValueError(
            "DOCLING_PARAMS must be a JSON object, got "
            f"{type(parsed).__name__}. "
            "Fix the value or unset it to use the standard pipeline."
        )
    return parsed


# Default configuration
DEFAULT_CONFIG: dict[str, str | int] = {
    "markdown_source_path": "/opt/airflow/data/markdown",
    "qdrant_collection": QDRANT_COLLECTION_DEFAULT,
    "embedding_model": "text-embedding-3-large",
    "chunk_size": 500,
    "chunk_overlap": 50,
}

default_args: dict[str, object] = {
    "owner": "airflow",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}
