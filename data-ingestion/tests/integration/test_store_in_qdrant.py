import os

import pytest
from shared.core.models import DocumentInfo, EmbeddedChunk, StoreResult
from shared.core.processor import store_in_qdrant

SAMPLE_DOC = DocumentInfo(
    file_path="/data/test.md",
    external_id="test-001",
    filename="test.md",
    display_name="Test",
    collection="test_collection",
    source="http://example.com/test-document",
)


def _make_embedded_chunk(
    text: str,
    embedding: list[float],
    doc: DocumentInfo = SAMPLE_DOC,
    chunk_index: int = 0,
) -> EmbeddedChunk:
    return EmbeddedChunk(
        document=doc,
        text=text,
        chunk_index=chunk_index,
        embedding=embedding,
    )


# Fixture for Qdrant credentials
@pytest.fixture
def qdrant_config():
    """Fixture providing Qdrant service configuration."""
    return {
        "host": "localhost",
        "port": "6333",
        "api_key": os.getenv("QDRANT_API_KEY", "CHANGE_ME_qdrant_api_key"),
    }


class TestStoreInQdrant:
    """Test suite for store_in_qdrant function."""

    def test_store_in_qdrant_empty_chunks(self, qdrant_config):
        """Test that empty embedded chunks list returns 0 points stored."""
        result = store_in_qdrant(
            embedded_chunks=[],
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert isinstance(result, StoreResult)
        assert result.points_stored == 0
        assert result.collections == {}

    def test_store_in_qdrant_valid_chunk(self, qdrant_config):
        """Test storing a valid embedded chunk with text and embedding vector."""
        embedded_chunks = [
            _make_embedded_chunk(
                text="This is chunk 1",
                embedding=[
                    -0.008117743767797947,
                    -0.015100204385817051,
                    -0.010522146709263325,
                    0.018016869202256203,
                    -0.05726263299584389,
                    -0.0192536823451519,
                    -0.020102839916944504,
                    0.07077528536319733,
                    0.016558537259697914,
                    0.03634755685925484,
                    0.03021886758506298,
                    0.0030781894456595182,
                    0.02425631880760193,
                    -0.005247228778898716,
                    -0.014767926186323166,
                    0.013263443484902382,
                    -0.014906374737620354,
                    0.011417452245950699,
                    -0.007310123182833195,
                    -0.019770560786128044,
                    0.03928268328309059,
                    0.015081744641065598,
                    -0.031381841748952866,
                    0.013651101849973202,
                    0.026656106114387512,
                    0.007568561937659979,
                    -0.017416922375559807,
                    0.011445142328739166,
                    -0.014897145330905914,
                    -0.009497622027993202,
                    0.019678261131048203,
                    0.034243129193782806,
                    -0.00825619325041771,
                    -0.014204898849129677,
                    0.02215188927948475,
                    0.0076147117651999,
                    0.030385008081793785,
                    0.0008324264199472964,
                    -0.005417982582002878,
                    -0.016300098970532417,
                    0.029185112565755844,
                    -0.03167720139026642,
                    -0.04197783023118973,
                    0.051097024232149124,
                    0.01484176516532898,
                    0.008980744518339634,
                    -0.01715848408639431,
                    -0.01783226989209652,
                    0.006788630969822407,
                    -0.038138169795274734,
                    0.0051133944652974606,
                    -0.015967819839715958,
                    0.021007373929023743,
                    -0.026489967480301857,
                    0.005325683392584324,
                    0.008556166663765907,
                    0.050100188702344894,
                    0.015663230791687965,
                    -0.0064978874288499355,
                ],
            )
        ]

        result = store_in_qdrant(
            embedded_chunks=embedded_chunks,
            qdrant_api_key=qdrant_config["api_key"],
            qdrant_host=qdrant_config["host"],
            qdrant_port=qdrant_config["port"],
        )

        assert isinstance(result, StoreResult)
        assert result.points_stored == 1
        assert result.collections == {"test_collection": 1}

    def test_store_in_qdrant_invalid_host(self, qdrant_config):
        """Test that invalid Qdrant host raises a connection error."""
        embedded_chunks = [
            _make_embedded_chunk(text="This is chunk 1", embedding=[0.1, 0.2, 0.3])
        ]

        with pytest.raises((ConnectionError, ValueError)):
            store_in_qdrant(
                embedded_chunks=embedded_chunks,
                qdrant_api_key=qdrant_config["api_key"],
                qdrant_host="invalid-host-that-does-not-exist",
                qdrant_port=qdrant_config["port"],
            )

    def test_store_in_qdrant_invalid_port(self, qdrant_config):
        """Test that invalid Qdrant port raises a connection error."""
        embedded_chunks = [
            _make_embedded_chunk(text="This is chunk 1", embedding=[0.1, 0.2, 0.3])
        ]

        with pytest.raises((ConnectionError, ValueError)):
            store_in_qdrant(
                embedded_chunks=embedded_chunks,
                qdrant_api_key=qdrant_config["api_key"],
                qdrant_host=qdrant_config["host"],
                qdrant_port="9999",
            )
