"""Unit tests for DOCLING_PARAMS handling (VLM pipeline support).

Covers:
* core.processor._build_docling_form_data -- multipart form construction.
* shared.config.resolve_docling_params -- env-var parsing (fails loudly on
  misconfiguration).
"""

import json
import os
from unittest.mock import patch

import pytest

from shared.core.processor import _build_docling_form_data
from shared.config import resolve_docling_params

# A realistic remote-VLM DOCLING_PARAMS value: the nested API config is a
# JSON-encoded string, exactly as it arrives from the .env file.
VLM_PARAMS = {
    "pipeline": "vlm",
    "vlm_pipeline_model_api": json.dumps(
        {
            "url": "http://local-litellm:4000/v1/chat/completions",
            "headers": {"Authorization": "Bearer secret"},
            "params": {"model": "gpt-5-mini", "max_completion_tokens": 4096},
            "timeout": 120,
            "response_format": "markdown",
        }
    ),
}


class TestBuildDoclingFormData:
    def test_defaults_when_no_params(self):
        data = _build_docling_form_data(None, 300.0)
        assert data == {"to_formats": "json", "document_timeout": "300.0"}

    def test_booleans_lowercased(self):
        data = _build_docling_form_data({"do_ocr": True, "force_ocr": False}, 120.0)
        assert data["do_ocr"] == "true"
        assert data["force_ocr"] == "false"

    def test_nested_value_json_encoded(self):
        data = _build_docling_form_data({"opts": {"a": 1}}, 300.0)
        assert data["opts"] == '{"a": 1}'

    def test_vlm_string_value_passed_through(self):
        data = _build_docling_form_data(VLM_PARAMS, 300.0)
        assert data["pipeline"] == "vlm"
        # The value stays a string and is valid JSON docling-serve can re-parse.
        inner = json.loads(data["vlm_pipeline_model_api"])
        assert inner["params"]["model"] == "gpt-5-mini"
        assert inner["url"].endswith("/v1/chat/completions")

    def test_pipeline_owned_fields_cannot_be_overridden(self):
        data = _build_docling_form_data(
            {"to_formats": "md", "document_timeout": "5"}, 300.0
        )
        # Ingestion must always get structured JSON back and own the timeout.
        assert data["to_formats"] == "json"
        assert data["document_timeout"] == "300.0"


class TestResolveDoclingParams:
    def test_unset_returns_empty(self):
        with patch.dict(os.environ, {"DOCLING_PARAMS": ""}):
            assert resolve_docling_params() == {}

    def test_whitespace_only_returns_empty(self):
        with patch.dict(os.environ, {"DOCLING_PARAMS": "   "}):
            assert resolve_docling_params() == {}

    def test_valid_json_object(self):
        with patch.dict(os.environ, {"DOCLING_PARAMS": '{"pipeline": "vlm"}'}):
            assert resolve_docling_params() == {"pipeline": "vlm"}

    def test_invalid_json_raises(self):
        with (
            patch.dict(os.environ, {"DOCLING_PARAMS": "{not valid"}),
            pytest.raises(ValueError, match="not valid JSON"),
        ):
            resolve_docling_params()

    def test_non_object_json_raises(self):
        with (
            patch.dict(os.environ, {"DOCLING_PARAMS": "[1, 2, 3]"}),
            pytest.raises(ValueError, match="must be a JSON object"),
        ):
            resolve_docling_params()
