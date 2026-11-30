"""Qdrant interaction helpers."""

import logging

from qdrant_client import QdrantClient, models

logger = logging.getLogger(__name__)


def get_external_ids_from_qdrant(
    client: QdrantClient, external_id_prefix: str
) -> set[str]:
    """Scroll all Qdrant collections and return every external_id matching a given prefix.

    Args:
        client: An open QdrantClient instance. The caller is responsible for
            closing it after this function returns.
        external_id_prefix: Only return external_ids that start with this prefix
            (e.g. ``"bookstack_"``).

    Returns:
        Set of ``external_id`` strings matching the prefix found across all collections.
    """
    collections = [c.name for c in client.get_collections().collections]
    if not collections:
        logger.info("No Qdrant collections found — nothing to query")
        return set()

    matched_ids: set[str] = set()
    MAX_ITERATIONS = 10000  # Backstop: allows up to 10 M records per collection

    for collection in collections:
        offset = None
        seen_offsets: set[str] = set()
        iteration = 0

        while True:
            if offset is not None:
                offset_str = str(offset)
                if offset_str in seen_offsets:
                    logger.error(
                        f"Circular pagination detected in collection '{collection}' "
                        f"at offset {offset}"
                    )
                    break
                seen_offsets.add(offset_str)

            iteration += 1
            if iteration > MAX_ITERATIONS:
                logger.error(
                    f"Maximum iterations ({MAX_ITERATIONS}) exceeded for collection "
                    f"'{collection}'. Processed {len(matched_ids)} external_ids so far."
                )
                break

            results, offset = client.scroll(
                collection_name=collection,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="external_id",
                            match=models.MatchText(text=external_id_prefix),
                        )
                    ]
                ),
                limit=1000,
                offset=offset,
                with_payload=["external_id"],
            )

            if len(results) == 0 and offset is not None:
                logger.warning(
                    f"Empty results but pagination continues in collection '{collection}'. "
                    "This indicates an API inconsistency. Stopping pagination."
                )
                break

            matched_ids.update(
                point.payload["external_id"]
                for point in results
                if point.payload and "external_id" in point.payload
            )

            if offset is None:
                break

        if iteration > 100:
            logger.info(
                f"Collection '{collection}' required {iteration} iterations "
                f"to scroll through all matching points"
            )

    return matched_ids
