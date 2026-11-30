"""Optional E2E test against a LIVE docling-serve running the remote VLM
pipeline. Skipped unless DOCLING_E2E_URL is set, e.g.:

    DOCLING_E2E_URL=http://localhost:5001 \
    DOCLING_E2E_PARAMS='{"pipeline":"vlm","vlm_pipeline_model_api":"{...}"}' \
    pytest tests/integration/test_vlm_e2e.py

It sends a tiny one-page PDF through the real stack (docling-serve -> LiteLLM
-> GPT) and asserts that text was extracted.
"""

import json
import os

import pytest

from shared.core.processor import _convert_via_docling
from docling_core.types.doc.document import DoclingDocument

E2E_URL = os.getenv("DOCLING_E2E_URL")

pytestmark = pytest.mark.skipif(
    not E2E_URL, reason="set DOCLING_E2E_URL to run the live VLM E2E test"
)

# Minimal valid single-page PDF containing the text 'Hello'.
_MINIMAL_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]"
    b"/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>endobj\n"
    b"4 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"5 0 obj<</Length 44>>stream\n"
    b"BT /F1 24 Tf 50 100 Td (Hello VLM) Tj ET\n"
    b"endstream endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF"
)


def test_vlm_extracts_text(tmp_path):
    params = json.loads(os.getenv("DOCLING_E2E_PARAMS", "{}"))
    pdf = tmp_path / "hello.pdf"
    pdf.write_bytes(_MINIMAL_PDF)

    doc = _convert_via_docling(
        str(pdf),
        docling_url=E2E_URL,
        docling_api_key=os.getenv("DOCLING_E2E_API_KEY", ""),
        document_timeout=float(os.getenv("DOCLING_E2E_TIMEOUT", "180")),
        docling_params=params,
    )

    assert isinstance(doc, DoclingDocument)
    text = " ".join(t.text for t in doc.texts)
    assert text.strip(), "VLM returned no text"
