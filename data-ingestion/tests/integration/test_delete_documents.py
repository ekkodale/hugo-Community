import os

import pytest
from shared.core.models import DocumentInfo, EmbeddedChunk
from shared.core.processor import delete_documents, store_in_qdrant
from qdrant_client import QdrantClient, models

COLLECTION = "test_delete_collection"

DOC_DELETE = DocumentInfo(
    file_path="/data/delete-me.md",
    external_id="delete-001",
    filename="delete-me.md",
    display_name="Delete Me",
    collection=COLLECTION,
    source="http://example.com/delete-me",
)

DOC_UPDATE = DocumentInfo(
    file_path="/data/update-me.md",
    external_id="update-001",
    filename="update-me.md",
    display_name="Update Me",
    collection=COLLECTION,
    source="http://example.com/update-me",
)

# A short dummy embedding — all tests that pre-populate Qdrant use this.
_EMBEDDING = [0.1, 0.2, 0.3]


@pytest.fixture
def qdrant_config():
    """Fixture providing Qdrant service configuration."""
    return {
        "host": "localhost",
        "port": "6333",
        "api_key": os.getenv("QDRANT_API_KEY", "CHANGE_ME_qdrant_api_key"),
    }


@pytest.fixture
def qdrant_client(qdrant_config):
    """Raw Qdrant client for assertions."""
    return QdrantClient(
        url=f"http://{qdrant_config['host']}:{qdrant_config['port']}",
        api_key=qdrant_config["api_key"],
        check_compatibility=False,
    )


def _store(doc: DocumentInfo, config: dict) -> None:
    """Helper: store a single point for a given DocumentInfo."""
    store_in_qdrant(
        embedded_chunks=[
            EmbeddedChunk(
                document=doc, text="sample text", chunk_index=0, embedding=_EMBEDDING
            )
        ],
        qdrant_api_key=config["api_key"],
        qdrant_host=config["host"],
        qdrant_port=config["port"],
    )


def _count_by_external_id(client: QdrantClient, external_id: str) -> int:
    """Return the number of points with a given external_id in COLLECTION."""
    result = client.scroll(
        collection_name=COLLECTION,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="external_id",
                    match=models.MatchValue(value=external_id),
                )
            ]
        ),
        limit=100,
        with_payload=True,
    )
    return len(result[0])


@pytest.fixture(autouse=True)
def cleanup(qdrant_client):
    """Delete the test collection before and after each test."""
    if qdrant_client.collection_exists(COLLECTION):
        qdrant_client.delete_collection(COLLECTION)
    yield
    if qdrant_client.collection_exists(COLLECTION):
        qdrant_client.delete_collection(COLLECTION)


class TestDeleteDocumentsEmptyInputs:
    """Both lists empty or only one list empty — no Qdrant call should be made."""

    def test_both_lists_empty_returns_zero(self, qdrant_config):
        """Both to_delete and to_update empty → returns 0 without contacting Qdrant."""
        result = delete_documents(
            to_delete=[],
            to_update=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )
        assert result == 0

    def test_only_to_delete_empty(self, qdrant_config):
        """to_delete empty but to_update populated → function uses to_update IDs."""
        _store(DOC_UPDATE, qdrant_config)

        result = delete_documents(
            to_delete=[],
            to_update=[DOC_UPDATE],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )
        assert result > 0

    def test_only_to_update_empty(self, qdrant_config):
        """to_update empty but to_delete populated → function uses to_delete IDs."""
        _store(DOC_DELETE, qdrant_config)

        result = delete_documents(
            to_delete=[DOC_DELETE.external_id],
            to_update=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )
        assert result > 0


class TestDeleteDocumentsNonExistentId:
    """Deleting an ID that is not stored — should not raise, just no points removed."""

    def test_nonexistent_id_does_not_raise(self, qdrant_config, qdrant_client):
        """An ID absent from all collections should not raise any error."""
        _store(DOC_DELETE, qdrant_config)  # ensure at least one collection exists

        result = delete_documents(
            to_delete=["does-not-exist-999"],
            to_update=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )
        assert result > 0  # collections were iterated

    def test_nonexistent_id_leaves_other_points_intact(
        self, qdrant_config, qdrant_client
    ):
        """Deleting a non-existent ID must not remove unrelated points."""
        _store(DOC_DELETE, qdrant_config)

        delete_documents(
            to_delete=["does-not-exist-999"],
            to_update=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert _count_by_external_id(qdrant_client, DOC_DELETE.external_id) == 1


class TestDeleteDocumentsToDelete:
    """Points whose external_id is in to_delete are removed."""

    def test_id_in_to_delete_is_removed(self, qdrant_config, qdrant_client):
        """A point stored under DOC_DELETE.external_id must be gone after deletion."""
        _store(DOC_DELETE, qdrant_config)
        assert _count_by_external_id(qdrant_client, DOC_DELETE.external_id) == 1

        delete_documents(
            to_delete=[DOC_DELETE.external_id],
            to_update=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert _count_by_external_id(qdrant_client, DOC_DELETE.external_id) == 0

    def test_to_delete_does_not_affect_other_documents(
        self, qdrant_config, qdrant_client
    ):
        """Deleting one ID must not remove points belonging to a different document."""
        _store(DOC_DELETE, qdrant_config)
        _store(DOC_UPDATE, qdrant_config)

        delete_documents(
            to_delete=[DOC_DELETE.external_id],
            to_update=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert _count_by_external_id(qdrant_client, DOC_DELETE.external_id) == 0
        assert _count_by_external_id(qdrant_client, DOC_UPDATE.external_id) == 1


class TestDeleteDocumentsToUpdate:
    """Points whose external_id matches a DocumentInfo in to_update are removed."""

    def test_documentinfo_in_to_update_is_removed(self, qdrant_config, qdrant_client):
        """A point stored under DOC_UPDATE.external_id must be gone after deletion."""
        _store(DOC_UPDATE, qdrant_config)
        assert _count_by_external_id(qdrant_client, DOC_UPDATE.external_id) == 1

        delete_documents(
            to_delete=[],
            to_update=[DOC_UPDATE],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert _count_by_external_id(qdrant_client, DOC_UPDATE.external_id) == 0

    def test_to_update_does_not_affect_other_documents(
        self, qdrant_config, qdrant_client
    ):
        """Deleting via DocumentInfo must not remove points of unrelated documents."""
        _store(DOC_DELETE, qdrant_config)
        _store(DOC_UPDATE, qdrant_config)

        delete_documents(
            to_delete=[],
            to_update=[DOC_UPDATE],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert _count_by_external_id(qdrant_client, DOC_UPDATE.external_id) == 0
        assert _count_by_external_id(qdrant_client, DOC_DELETE.external_id) == 1
