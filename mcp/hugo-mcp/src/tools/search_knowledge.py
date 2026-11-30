"""
Knowledge base search tool for the Hugo MCP Server.

Uses LiteLLM to embed the query and Qdrant to find semantically similar
document chunks. Returns the top-N results with text and source metadata.
"""

import json
import logging
from collections.abc import Callable

import httpx
from config import McpConfig
from qdrant_client import QdrantClient

logger = logging.getLogger(__name__)

# Default tool description shown to the LLM (FastMCP reads the callable's
# docstring). Used unless overridden at runtime via SEARCH_KNOWLEDGE_DESCRIPTION
# (config.search_knowledge_description), which lets operators tune how the model
# calls the tool — query rules, recall strategy, answer contract — without a
# code change.
_SEARCH_KNOWLEDGE_DOC = """Durchsucht die Wissensdatenbank nach relevanten Informationen.

Nutze dieses Tool, wann immer die Anfrage Themen betrifft, die in der
verbundenen Wissensdatenbank abgedeckt sein könnten (z. B. interne Wikis,
Dokumentation, Handbücher, hochgeladene Dokumente).

Vektor-/RAG-Suche über eine Wissensbasis. Wandelt die Anfrage in ein Vektor-Embedding um
und führt eine semantische Ähnlichkeitssuche in der verbundenen Qdrant-Collection durch.
Liefert die relevantesten Textpassagen zusammen mit ihren Quellen-Metadaten zurück.

Sie findet das, was _einem_ Thema am nächsten liegt - und übersieht Vorhandenes häufig,
v.a. bei Eigennamen/Orten.

## A. Query aufbereiten

1. **Denoising:** Höflichkeits-/Meta-Floskeln entfernen („Bitte suche …", „Kannst du finden …") — das Embedding soll den inhaltlichen Kern erfassen.
2. **Quellsystem-Angaben herauslösen:** Nennt der Nutzer ein Quellsystem (z.B. „im Handbuch", „im Wiki", „in <System>"), nimm es aus dem Query-Text heraus — es dient ggf. der Quellen-Eingrenzung, nicht dem Embedding.
3. **Sprache beibehalten:** nicht übersetzen — Konsistenz mit dem Index geht vor.
4. **Ein Thema pro Query.** Mehrteilige Anfragen in Teilthemen zerlegen, je Teilthema ein Aufruf; bei mehreren Queries OpenWebUI Task Management nutzen (eine Task pro Query).
5. **Query-Stil:** natürliche Frage bei Eigennamen/Orten/Projekten; 2–5 Fachbegriffe bei abstrakten Konzepten. Keine Füllwörter.

## B. Pflicht-Format der Query

Jede Query in genau dieses Template wickeln, bevor sie an das Tool geht:

```
Instruct: Given a search query, retrieve relevant passages that answer the query
Query: <aufbereitete Query>
```

## C. Mehrstufiger Recall (zwingend bei Eigennamen-/Faktenfragen)

Nie nach EINER Suche „nicht vorhanden" schließen. Reformuliere:
(1) volle Frage → (2) reiner Eigenname → (3) Eigenname + Kontextbegriffe → (4) Synonyme → (5) Ende.
Dateinamen aus Treffern als neue Suchbegriffe nutzen. Treffer nach **Inhalt** bewerten,
nicht nach Position; generische Parameter-/Namenskonventions-Listen ignorieren, wenn sie
thematisch nicht passen. Sollte mit Schritt (5) keine Treffer liefern, dann versuche die Query mit eigenem Wissen zu beantworten und klar kennzeichnen,
dass die Antwort nicht aus der Wissensbasis stammt.

## D. Antwort-Kontrakt

- **Nichts erfinden.** Fehlt etwas, sag es klar — als „in meinen Suchen nicht gefunden",
  **erst** nach Schritt C, nicht „nicht in der Wissensbasis".
- **Struktur der Antwort:**
    - **Zitat:** wörtliche/Kern-Passage aus der Quelle.
    - **Erläuterung:** verständliche Einordnung mit Bezug auf die Frage.
    - **Quelle:** `[Titel](URL)` — Links unverändert im Markdown-Format.
- **Encoding korrigieren:** Unicode-Artefakte glätten (z.B. `\00fc` → ü).

## Beispiel

„Hat <Organisation> etwas für <Kunde> in <Ort> gemacht?"
→ volle Frage → „<Kunde> <Ort>" → „<Kunde> <Kontextbegriff> <Ort>" → ggf. Dateiname aus Treffern.
(Jede Query im Instruct/Query-Format; kein „nicht vorhanden" nach dem ersten Versuch.)


Args:
    query: Die Suchanfrage in natürlicher Sprache. Formuliere sie als
        vollständige Frage; Stichwort-Fragmente funktionieren schlechter.

Returns:
    JSON-Array mit Ergebnissen, jeweils mit:
        - 'score':  Relevanz (0–1, höher = relevanter)
        - 'text':   die gefundene Textpassage
        - 'source': optional {'name', 'url'} als Verweis auf das Quelldokument
    Ein leeres Array bedeutet, dass nichts Relevantes gefunden wurde.
    Bei einem Fehler wird stattdessen ein Objekt {'error', 'message'}
    zurückgegeben.
"""


def create_search_knowledge_tool(config: McpConfig) -> Callable:
    """Create and return the search_knowledge tool function bound to the given config.

    Validates required config and initialises a shared Qdrant client.

    Args:
        config: Loaded McpConfig instance.

    Returns:
        A callable suitable for registration with FastMCP via mcp.add_tool().

    Raises:
        ValueError: If required configuration values are missing.
    """
    # ── Validate required config ──────────────────────────────────────────────
    missing = []
    if not config.qdrant_url:
        missing.append("QDRANT_URL")
    if not config.qdrant_collection_name:
        missing.append("QDRANT_COLLECTION_NAME")
    if not config.litellm_base_url:
        missing.append("LITELLM_BASE_URL")
    if missing:
        raise ValueError(
            f"search_knowledge tool requires these environment variables: {', '.join(missing)}."
        )

    # Normalise base URL: ensure it ends with exactly one /v1 and no trailing
    # slash, so the request path below is always `.../v1/embeddings` regardless
    # of whether the configured URL ends in `/v1`, `/v1/`, or has no suffix.
    base_url = config.litellm_base_url.rstrip("/")
    if not base_url.endswith("/v1"):
        base_url = f"{base_url}/v1"

    # Static per-tool values, computed once: the embeddings endpoint and the
    # Authorization header never change between calls.
    embeddings_url = f"{base_url}/embeddings"
    embedding_headers = {"Authorization": f"Bearer {config.litellm_api_key or ''}"}

    # ── Shared clients (one connection pool each, reused across requests) ──────
    # Both clients live for the process lifetime; the process owning them exits
    # on shutdown, so no explicit close hook is needed (matches Qdrant above).
    qdrant = QdrantClient(
        url=config.qdrant_url,
        api_key=config.qdrant_api_key,
        check_compatibility=False,
    )
    # One httpx.Client keeps TCP+TLS connections to LiteLLM alive (keep-alive
    # reuse) instead of opening and tearing one down per query.
    http = httpx.Client(timeout=config.litellm_timeout_seconds)
    logger.info(
        f"search_knowledge tool initialised — collection: {config.qdrant_collection_name}, "
        f"limit: {config.qdrant_results_limit}, "
        f"score_threshold: {config.qdrant_score_threshold}"
    )

    def search_knowledge(query: str) -> str:
        logger.info(f"search_knowledge called — query: {query!r}")

        # Network and backend errors are returned to the client as a structured
        # JSON error rather than propagating as an opaque tool failure, so the
        # LLM can surface a meaningful message instead of a stack trace.
        try:
            # 1. Embed query via LiteLLM (reuses the shared connection pool)
            response = http.post(
                embeddings_url,
                headers=embedding_headers,
                json={"model": config.embedding_model, "input": query},
            )
            response.raise_for_status()
            query_vector: list[float] = response.json()["data"][0]["embedding"]
        except httpx.HTTPError as exc:
            # Log the full detail server-side, but return only a generic message:
            # str(exc) on a connection error embeds the backend URL/host (and can
            # carry embedded credentials), which must never reach the client/LLM.
            logger.error(f"search_knowledge embedding request failed: {exc}")
            return json.dumps(
                {"error": "embedding_failed", "message": "Failed to embed the query."},
                ensure_ascii=False,
            )

        # 2. Vector search in Qdrant
        search_params: dict = {
            "collection_name": config.qdrant_collection_name,
            "query": query_vector,
            "limit": config.qdrant_results_limit,
            "with_payload": True,
        }
        if config.qdrant_score_threshold is not None:
            search_params["score_threshold"] = config.qdrant_score_threshold

        try:
            results = qdrant.query_points(**search_params)
        except Exception as exc:
            # As above: keep the backend detail in the log only — str(exc) on a
            # Qdrant/connection error can leak the configured URL/host.
            logger.error(f"search_knowledge Qdrant query failed: {exc}")
            return json.dumps(
                {"error": "search_failed", "message": "Failed to search the knowledge base."},
                ensure_ascii=False,
            )

        # 3. Format results
        formatted = []
        for point in results.points:
            if not point.payload or not point.payload.get("text"):
                logger.warning(f"Skipping point {point.id} — missing text payload")
                continue

            payload = point.payload
            # Metadata may be nested under a "metadata" key or at the top level
            meta = payload.get("metadata", payload)

            result: dict = {
                "score": round(point.score, 4),
                "text": payload["text"],
            }

            # Only attach a source when the payload actually carries one — a real
            # URL plus a label (display_name or filename). `source` may live in the
            # nested metadata block or at the top level, so check both.
            url = meta.get("source") or payload.get("source") or ""
            label = meta.get("display_name") or meta.get("filename")
            if url and label:
                result["source"] = {"name": label, "url": url}
            else:
                logger.warning(
                    f"Point {point.id} has no usable source information in payload."
                )

            formatted.append(result)

        logger.info(f"search_knowledge returning {len(formatted)} results")
        return json.dumps(formatted, indent=2, ensure_ascii=False)

    # The configured override wins when set; otherwise fall back to the built-in
    # default. FastMCP reads this docstring to populate the tool description.
    search_knowledge.__doc__ = config.search_knowledge_description or _SEARCH_KNOWLEDGE_DOC
    return search_knowledge
