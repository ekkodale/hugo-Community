import json
import logging
import re
import time
import uuid
from collections import defaultdict
from pathlib import Path

import httpx
import tiktoken
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.hierarchical_chunker import (
    ChunkingDocSerializer,
    ChunkingSerializerProvider,
)
from docling_core.transforms.chunker.tokenizer.openai import OpenAITokenizer
from docling_core.transforms.serializer.markdown import MarkdownTableSerializer
from docling_core.types.doc.document import DoclingDocument
from pydantic import ValidationError
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException
from shared.core.models import (DocumentChunk, DocumentInfo, EmbeddedChunk,
                                StoreResult)
from tenacity import (retry, retry_if_exception, stop_after_attempt,
                      wait_exponential)

logger = logging.getLogger(__name__)

_BASE64_IMAGE_RE = re.compile(r"\(data:image/[^;]+;base64,[^)]*\)")

# When a table is split across chunks, the HybridChunker repeats the table
# header but inserts a blank line between the repeated header row and the
# Markdown separator row (``| ... |`` \n\n ``|---|``). That is invalid Markdown
# and would keep the chunk from rendering/parsing as a table. This collapses the
# gap so split-table chunks stay valid Markdown.
_TABLE_HEADER_GAP_RE = re.compile(r"(\|[^\n]*\|)\n(?:[ \t]*\n)+(\|[\s\-:|]+\|)")


def _strip_base64_images(dl_doc: DoclingDocument) -> DoclingDocument:
    """Remove base64 image data from all text items in a DoclingDocument.

    Iterates over ``dl_doc.texts`` and replaces any inline base64 image
    references with just the alt text. This prevents raw base64 strings
    from reaching the chunker and ultimately Qdrant.
    When a VLM is enabled in Docling, it replaces images with descriptions
    before this point, so the regex will simply find nothing.
    """
    for text_item in dl_doc.texts:
        text_item.text = _BASE64_IMAGE_RE.sub(r"", text_item.text)
    return dl_doc


class _MarkdownTableSerializerProvider(ChunkingSerializerProvider):
    """Serialize tables as Markdown instead of the default triplet notation.

    The default table serializer flattens tables into ``label = value``
    triplets, which destroys the structure Docling (incl. the VLM pipeline)
    extracted. Emitting Markdown tables keeps rows/columns intact in the
    embedded text and in the Qdrant ``payload.text``.
    """

    def get_serializer(self, doc: DoclingDocument) -> ChunkingDocSerializer:
        return ChunkingDocSerializer(
            doc=doc,
            table_serializer=MarkdownTableSerializer(),
        )


def _normalize_chunk_markdown(text: str) -> str:
    """Repair invalid Markdown introduced by the chunker's table-header repetition.

    See :data:`_TABLE_HEADER_GAP_RE`. Safe on non-table text (no match, no-op).
    """
    return _TABLE_HEADER_GAP_RE.sub(r"\1\n\2", text)


def _chunk_start_page(chunk: object) -> int | None:
    """Return the 1-based page a chunk starts on, or ``None`` if unknown.

    Docling attaches per-item provenance to each chunk via
    ``chunk.meta.doc_items[*].prov[*].page_no``. A chunk may span several
    pages (the ``HybridChunker`` merges peer items); the smallest page number
    is the page the chunk *starts* on, which is the natural citation anchor.

    Pageless formats (e.g. Markdown) carry no provenance, so ``prov`` is empty
    and this returns ``None``. Access is fully defensive so a chunker/schema
    change can never break ingestion over a missing page number.
    """
    meta = getattr(chunk, "meta", None)
    doc_items = getattr(meta, "doc_items", None) or []
    pages = [
        prov.page_no
        for item in doc_items
        for prov in (getattr(item, "prov", None) or [])
        if getattr(prov, "page_no", None) is not None
    ]
    return min(pages) if pages else None


def _build_chunker() -> HybridChunker:
    """Create a chunker that runs fully in-process using tiktoken."""
    tokenizer = OpenAITokenizer(
        tokenizer=tiktoken.get_encoding("cl100k_base"),
        max_tokens=512,
    )
    return HybridChunker(
        tokenizer=tokenizer,
        serializer_provider=_MarkdownTableSerializerProvider(),
    )


def _build_docling_form_data(
    docling_params: dict | None,
    document_timeout: float,
) -> dict[str, str]:
    """Build the multipart form ``data`` for the docling-serve convert call.

    The configured ``docling_params`` (e.g. to enable the VLM pipeline via a
    remote API) are merged in first, then the fields that this pipeline must
    control itself are enforced last so they always win:

    * ``to_formats=json`` -- ingestion parses ``json_content`` into a
      :class:`DoclingDocument`, so JSON output is mandatory regardless of any
      ``response_format`` set inside the VLM options.
    * ``document_timeout`` -- the per-document timeout is owned by the caller.

    Because ``/v1/convert/file`` is a multipart endpoint, every value must be a
    string. Nested values (e.g. ``vlm_pipeline_model_api``) are JSON-encoded so
    they survive as a single form field, and booleans are lower-cased to valid
    JSON literals. This makes the function robust whether ``DOCLING_PARAMS``
    supplies ``vlm_pipeline_model_api`` as a nested object or as a JSON string.
    """
    data: dict[str, str] = {}
    for key, value in (docling_params or {}).items():
        if isinstance(value, bool):
            data[key] = "true" if value else "false"
        elif isinstance(value, (dict, list)):
            data[key] = json.dumps(value)
        else:
            data[key] = str(value)

    # Fields this pipeline owns -- enforced last so docling_params cannot break them.
    data["to_formats"] = "json"
    data["document_timeout"] = str(document_timeout)
    return data


def _convert_via_docling(
    file_path: str,
    docling_url: str = "http://localhost:5001",
    docling_api_key: str = "",
    document_timeout: float = 300.0,
    docling_params: dict | None = None,
) -> DoclingDocument:
    """Convert a single document via the docling-serve v1 API.

    Sends the file to ``/v1/convert/file`` and parses the JSON response
    back into a :class:`~docling_core.types.doc.DoclingDocument` for
    downstream chunking.

    Args:
        file_path: Absolute path to the source file.
        docling_url: Base URL of the docling instance
            (e.g. ``http://localhost:5001``).
        docling_api_key: Optional API key for docling authentication
            (set via ``DOCLING_API_KEY`` env var; leave empty if not needed).
        document_timeout: Per-document conversion timeout passed to Docling
            internally (seconds). Docling aborts and returns a failure response
            after this time. The HTTP client timeout is set to
            ``document_timeout + 60`` to ensure Docling has time to respond
            after its internal abort.

    Returns:
        A :class:`DoclingDocument` parsed from the conversion result.

    Raises:
        RuntimeError: If docling reports a conversion failure or timeout.
        httpx.HTTPStatusError: On non-2xx HTTP responses.
    """
    path = Path(file_path)
    headers = {"X-Api-Key": docling_api_key} if docling_api_key else {}
    http_timeout = httpx.Timeout(document_timeout + 60.0)
    form_data = _build_docling_form_data(docling_params, document_timeout)

    with httpx.Client(timeout=http_timeout) as client:
        with open(file_path, "rb") as f:
            response = client.post(
                f"{docling_url}/v1/convert/file",
                files=[("files", (path.name, f))],
                data=form_data,
                headers=headers,
            )
        response.raise_for_status()

    result = response.json()
    status = result.get("status", "")
    if status not in ("success", "partial_success"):
        errors = result.get("errors", [])
        raise RuntimeError(
            f"Docling conversion failed for {path.name} (status={status}): {errors}"
        )

    json_content = (result.get("document") or {}).get("json_content")
    if json_content is None:
        raise RuntimeError(
            f"Docling returned no JSON content for {path.name} (status={status}). "
            "Document may have partially failed conversion."
        )

    return DoclingDocument.model_validate(json_content)


def chunk_documents(
    documents: list[DocumentInfo],
    docling_url: str = "http://localhost:5001",
    docling_api_key: str = "",
    document_timeout: float = 300.0,
    docling_failure_recovery_wait: float = 30.0,
    docling_params: dict | None = None,
) -> list[DocumentChunk]:
    """Split documents into smaller chunks, carrying per-document metadata.

    Document conversion is delegated to a running docling instance
    via its ``/v1/convert/file`` REST endpoint. Chunking is performed
    locally with :class:`~docling_core.transforms.chunker.hybrid_chunker.HybridChunker`.

    If Docling reports a timeout or conversion failure for a document, that
    document is skipped with a warning rather than failing the entire task.

    Args:
        documents: List of DocumentInfo objects describing each source document.
        docling_url: Base URL of the docling instance
            (e.g. ``http://localhost:5001``).
        docling_api_key: Optional API key for docling authentication.
        document_timeout: Per-document timeout passed to Docling internally
            (seconds). Documents exceeding this limit are skipped.
        docling_failure_recovery_wait: Seconds to wait after a Docling failure
            before processing the next document.

    Returns:
        List of :class:`~tasks.models.DocumentChunk` objects.
    """
    chunker = _build_chunker()
    chunks: list[DocumentChunk] = []
    skipped: list[str] = []

    for num_processed_documents, doc_info in enumerate(documents):
        try:
            dl_doc = _convert_via_docling(
                doc_info.file_path,
                docling_url,
                docling_api_key,
                document_timeout,
                docling_params=docling_params,
            )
        except (
            RuntimeError,
            httpx.TransportError,
            httpx.HTTPStatusError,
            ValidationError,
        ) as exc:
            logger.warning(
                "Skipping document '%s' (Docling error): %s",
                doc_info.filename,
                exc,
            )
            skipped.append(doc_info.filename)
            if docling_failure_recovery_wait > 0:
                logger.info(
                    "Waiting %.0fs for Docling to recover before next document.",
                    docling_failure_recovery_wait,
                )
                time.sleep(docling_failure_recovery_wait)
            continue

        # Remove base64 image data before chunking so it never reaches Qdrant.
        _strip_base64_images(dl_doc)

        for i, chunk in enumerate(chunker.chunk(dl_doc=dl_doc)):
            logger.debug(f"=== {i} ({doc_info.filename}) ===")
            logger.debug(f"chunk.text:\n{f'{chunk.text[:300]}…'!r}")

            enriched_text = chunker.contextualize(chunk=chunk)
            enriched_text = _normalize_chunk_markdown(enriched_text)
            logger.debug(
                f"chunker.contextualize(chunk):\n{f'{enriched_text[:300]}…'!r}"
            )

            page = _chunk_start_page(chunk)
            chunks.append(
                DocumentChunk(
                    document=doc_info,
                    text=enriched_text,
                    chunk_index=i,
                    page=page,
                )
            )

        if num_processed_documents % 100 == 0:
            logger.info(
                f"Processed {num_processed_documents}/{len(documents)} documents"
            )

    if skipped:
        logger.warning(
            "Skipped %d document(s) due to Docling errors: %s",
            len(skipped),
            skipped,
        )
    logger.info(f"Created {len(chunks)} chunks from {len(documents)} documents")
    return chunks


def generate_embeddings(
    chunks: list[DocumentChunk],
    model: str,
    litellm_host: str = "localhost",
    litellm_port: str = "4000",
    litellm_api_key: str = "",
    batch_size: int = 32,
    timeout: float = 120.0,
) -> list[EmbeddedChunk]:
    """Generate embeddings for each chunk via LiteLLM.

    Chunks are sent in batches to the embeddings API, significantly reducing
    the number of HTTP round trips compared to one-request-per-chunk.

    Args:
        chunks: List of :class:`~tasks.models.DocumentChunk` objects.
        model: Model name for embeddings.
        litellm_host: Host of LiteLLM service.
        litellm_port: Port of LiteLLM service.
        litellm_api_key: API key for LiteLLM.
        batch_size: Number of chunks to embed per API request (default: 32).
        timeout: HTTP timeout in seconds for each embedding batch request (default: 120).

    Returns:
        List of :class:`~tasks.models.EmbeddedChunk` objects in the same order
        as the input chunks.
    """
    base_url = f"http://{litellm_host}:{litellm_port}/v1"
    embedded: list[EmbeddedChunk] = []
    total_batches = (len(chunks) + batch_size - 1) // batch_size
    logger.info(
        f"Base URL: {base_url}, Model: {model}, chunks: {len(chunks)}, batch_size: {batch_size}, batches: {total_batches}"
    )

    @retry(
        retry=retry_if_exception(
            lambda e: (
                isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 429
            )
        ),
        wait=wait_exponential(multiplier=2, min=2, max=60),
        stop=stop_after_attempt(8),
        reraise=True,
    )
    def _post_batch(client: httpx.Client, payload: dict) -> httpx.Response:
        response = client.post(
            f"{base_url}/embeddings",
            headers={"Authorization": f"Bearer {litellm_api_key}"},
            json=payload,
        )
        response.raise_for_status()
        return response

    with httpx.Client(timeout=timeout) as client:
        for batch_num, batch_start in enumerate(range(0, len(chunks), batch_size)):
            batch = chunks[batch_start : batch_start + batch_size]
            response = _post_batch(
                client, {"model": model, "input": [chunk.text for chunk in batch]}
            )
            # Sort by index to guarantee order matches the input batch
            data = sorted(response.json()["data"], key=lambda x: x["index"])
            for chunk, item in zip(batch, data, strict=True):
                embedded.append(
                    EmbeddedChunk(**chunk.model_dump(), embedding=item["embedding"])
                )
            logger.info(
                f"Embedded batch {batch_num + 1}/{total_batches} ({min(batch_start + batch_size, len(chunks))}/{len(chunks)} chunks)"
            )

    logger.info(f"Generated embeddings for {len(embedded)} chunks")
    return embedded


def store_in_qdrant(
    embedded_chunks: list[EmbeddedChunk],
    qdrant_api_key: str,
    qdrant_host: str = "localhost",
    qdrant_port: str = "6333",
    batch_size: int = 100,
    timeout: int = 300,
) -> StoreResult:
    """Store embedded chunks in Qdrant, grouped by their document's collection.

    Args:
        embedded_chunks: List of :class:`~tasks.models.EmbeddedChunk` objects.
        qdrant_api_key: API key for Qdrant.
        qdrant_host: Host of Qdrant service.
        qdrant_port: Port of Qdrant service.
        batch_size: Number of points per upsert request (default: 100).
        timeout: HTTP timeout in seconds for Qdrant requests (default: 300).

    Returns:
        :class:`~tasks.models.StoreResult` with total and per-collection counts.
    """
    if not embedded_chunks:
        logger.warning("No chunks to store")
        return StoreResult(points_stored=0, collections={})

    client: QdrantClient = QdrantClient(
        url=f"http://{qdrant_host}:{qdrant_port}",
        api_key=qdrant_api_key,
        check_compatibility=False,
        timeout=timeout,
    )

    try:
        vector_size: int = len(embedded_chunks[0].embedding)

        by_collection: dict[str, list[EmbeddedChunk]] = defaultdict(list)
        for chunk in embedded_chunks:
            by_collection[chunk.document.collection].append(chunk)

        collections_stored: dict[str, int] = {}

        for collection, col_chunks in by_collection.items():
            try:
                if not client.collection_exists(collection_name=collection):
                    client.create_collection(
                        collection_name=collection,
                        vectors_config=models.VectorParams(
                            size=vector_size, distance=models.Distance.COSINE
                        ),
                    )
            except Exception as e:
                logger.error(f"Error checking/creating collection '{collection}': {e}")
                raise

            points = [
                models.PointStruct(
                    id=str(uuid.uuid4()),
                    vector=chunk.embedding,
                    payload={
                        "external_id": chunk.document.external_id,
                        "filename": chunk.document.filename,
                        "display_name": chunk.document.display_name,
                        "source": chunk.document.source,
                        "chunk_index": chunk.chunk_index,
                        "text": chunk.text,
                        # Only carry a page when the chunk had provenance so
                        # pageless docs don't store a null key.
                        **({"page": chunk.page} if chunk.page is not None else {}),
                        **chunk.document.metadata,
                    },
                )
                for chunk in col_chunks
            ]

            for batch_start in range(0, len(points), batch_size):
                client.upsert(
                    collection_name=collection,
                    points=points[batch_start : batch_start + batch_size],
                )
            collections_stored[collection] = len(points)
            logger.info(f"Stored {len(points)} points in collection '{collection}'")

        return StoreResult(
            points_stored=sum(collections_stored.values()),
            collections=collections_stored,
        )
    except ResponseHandlingException as e:
        raise ConnectionError(str(e)) from e
    finally:
        client.close()


def delete_documents(
    to_delete: list[str],
    to_update: list[DocumentInfo],
    qdrant_api_key: str,
    qdrant_host: str = "localhost",
    qdrant_port: str = "6333",
) -> int:
    """Delete Qdrant points by external_id across all collections.

    Searches every collection in Qdrant so the caller does not need to know
    which collection a document was stored in.

    Args:
        to_delete: External ID strings whose points should be permanently removed.
        to_update: :class:`~tasks.models.DocumentInfo` objects whose existing
            points should be removed before re-ingestion (update workflow).
            The ``external_id`` field is extracted automatically.
        qdrant_api_key: API key for Qdrant.
        qdrant_host: Host of Qdrant service.
        qdrant_port: Port of Qdrant service.

    Returns:
        Number of collections in which a delete operation was issued.
    """
    external_ids: list[str] = to_delete + [doc.external_id for doc in to_update]

    if not external_ids:
        logger.warning("No IDs provided for deletion")
        return 0

    client: QdrantClient = QdrantClient(
        url=f"http://{qdrant_host}:{qdrant_port}",
        api_key=qdrant_api_key,
        check_compatibility=False,
    )

    try:
        collections = [c.name for c in client.get_collections().collections]
        if not collections:
            logger.warning("No collections found in Qdrant")
            return 0

        for collection in collections:
            client.delete(
                collection_name=collection,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="external_id",
                                match=models.MatchAny(any=external_ids),
                            )
                        ]
                    )
                ),
            )
            logger.info(
                f"Issued delete for {len(external_ids)} external_id(s) in collection '{collection}'"
            )

        logger.info(
            f"Delete issued across {len(collections)} collection(s) for {len(external_ids)} external_id(s)"
        )
        return len(collections)
    finally:
        client.close()
