"""Integration tests for _convert_via_docling and chunk_documents wiring.

The docling-serve HTTP call is mocked (no live server), so these assert the
request *shape* -- that DOCLING_PARAMS (incl. the remote VLM config) is
forwarded into the multipart form, the API key header is set, and
``to_formats=json`` is always enforced.
"""

import json
from unittest.mock import MagicMock, patch

from shared.core.models import DocumentInfo
from shared.core.processor import _convert_via_docling, chunk_documents
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel

VLM_PARAMS = {
    "pipeline": "vlm",
    "vlm_pipeline_model_api": json.dumps(
        {
            "url": "http://local-litellm:4000/v1/chat/completions",
            "params": {"model": "gpt-5-mini", "max_completion_tokens": 4096},
            "timeout": 120,
            "response_format": "markdown",
        }
    ),
}


def _doc_with_text(name: str = "t") -> DoclingDocument:
    doc = DoclingDocument(name=name)
    doc.add_heading(text="Heading")
    doc.add_text(label=DocItemLabel.PARAGRAPH, text="Some body text for chunking.")
    return doc


def _make_info(file_path: str) -> DocumentInfo:
    return DocumentInfo(
        file_path=file_path,
        external_id="e-1",
        filename="doc.md",
        display_name="doc",
        collection="c",
        source="https://example.com",
    )


def _mock_docling_response(json_content: dict) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = {
        "status": "success",
        "document": {"json_content": json_content},
    }
    return resp


class TestConvertViaDocling:
    def test_forwards_vlm_params_and_enforces_json(self, tmp_path):
        f = tmp_path / "doc.pdf"
        f.write_bytes(b"%PDF-1.4 minimal")
        json_content = _doc_with_text().model_dump(mode="json")

        with patch("shared.core.processor.httpx.Client") as MockClient:
            client = MockClient.return_value.__enter__.return_value
            client.post.return_value = _mock_docling_response(json_content)

            result = _convert_via_docling(
                str(f),
                docling_url="http://docling:5001",
                docling_api_key="secret-key",
                docling_params=VLM_PARAMS,
            )

        assert isinstance(result, DoclingDocument)
        _, kwargs = client.post.call_args
        data = kwargs["data"]
        assert data["pipeline"] == "vlm"
        assert data["to_formats"] == "json"
        assert json.loads(data["vlm_pipeline_model_api"])["params"]["model"] == "gpt-5-mini"
        assert kwargs["headers"] == {"X-Api-Key": "secret-key"}

    def test_no_params_still_requests_json(self, tmp_path):
        f = tmp_path / "doc.pdf"
        f.write_bytes(b"%PDF-1.4 minimal")
        json_content = _doc_with_text().model_dump(mode="json")

        with patch("shared.core.processor.httpx.Client") as MockClient:
            client = MockClient.return_value.__enter__.return_value
            client.post.return_value = _mock_docling_response(json_content)

            _convert_via_docling(str(f))

        _, kwargs = client.post.call_args
        assert kwargs["data"]["to_formats"] == "json"
        assert "pipeline" not in kwargs["data"]
        # No API key -> no auth header.
        assert kwargs["headers"] == {}


class TestChunkDocumentsForwardsParams:
    @patch("shared.core.processor._convert_via_docling")
    def test_docling_params_passed_through(self, mock_convert, tmp_path):
        p = tmp_path / "doc.md"
        p.write_text("# Heading\n\nSome body text for chunking.")
        mock_convert.return_value = _doc_with_text()

        chunk_documents([_make_info(str(p))], docling_params=VLM_PARAMS)

        assert mock_convert.call_args.kwargs["docling_params"] == VLM_PARAMS
