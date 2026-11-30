from types import SimpleNamespace
from unittest.mock import patch

import httpx

from shared.core.models import DocumentInfo
from shared.core.processor import _chunk_start_page, chunk_documents
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel


def make_document_info(file_path: str, filename: str) -> DocumentInfo:
    return DocumentInfo(
        file_path=file_path,
        external_id=f"test-{filename}",
        filename=filename,
        display_name=filename,
        collection="test-collection",
        source="https://example.com",
    )


def _build_docling_doc(name: str, sections: list[tuple[str, str]]) -> DoclingDocument:
    """Build a minimal DoclingDocument for testing.

    Args:
        name: Document name.
        sections: List of (heading, body_text) tuples.
    """
    doc = DoclingDocument(name=name)
    for heading, body in sections:
        doc.add_heading(text=heading)
        doc.add_text(label=DocItemLabel.PARAGRAPH, text=body)
    return doc


class TestChunkDocuments:
    """Test suite for chunk_documents function."""

    def test_chunk_documents_no_documents(self):
        """Test that empty document list returns empty chunks list."""
        result = chunk_documents([])

        assert result == []

    @patch("shared.core.processor._convert_via_docling")
    def test_chunk_documents_two_simple_documents(self, mock_convert, tmp_path):
        """Test that two simple short documents result in 2 chunks."""
        doc1_path = tmp_path / "doc1.md"
        doc1_path.write_text("# Simple Document 1\n\nThis is a short document.")

        doc2_path = tmp_path / "doc2.md"
        doc2_path.write_text("# Simple Document 2\n\nThis is another short document.")

        # Mock docling-serve responses
        mock_convert.side_effect = [
            _build_docling_doc(
                "doc1", [("Simple Document 1", "This is a short document.")]
            ),
            _build_docling_doc(
                "doc2", [("Simple Document 2", "This is another short document.")]
            ),
        ]

        documents = [
            make_document_info(str(doc1_path), "doc1.md"),
            make_document_info(str(doc2_path), "doc2.md"),
        ]
        result = chunk_documents(documents)

        assert len(result) == 2
        assert all(isinstance(chunk.text, str) for chunk in result)
        assert all(len(chunk.text) > 0 for chunk in result)
        assert mock_convert.call_count == 2

    @patch("shared.core.processor._convert_via_docling")
    def test_chunk_documents_carries_document_metadata(self, mock_convert, tmp_path):
        """Test that each chunk carries the originating document's metadata."""
        doc_path = tmp_path / "guide.md"
        doc_path.write_text("# Guide\n\nThis is a short guide.")

        mock_convert.return_value = _build_docling_doc(
            "guide", [("Guide", "This is a short guide.")]
        )

        doc = DocumentInfo(
            file_path=str(doc_path),
            external_id="guide-001",
            filename="guide.md",
            display_name="Guide",
            collection="docs",
            source="https://example.com",
            metadata={"categories": ["engineering"]},
        )
        result = chunk_documents([doc])

        assert len(result) >= 1
        chunk = result[0]
        assert chunk.document.filename == "guide.md"
        assert chunk.document.external_id == "guide-001"
        assert chunk.document.collection == "docs"
        assert chunk.document.source == "https://example.com"
        assert chunk.document.metadata == {"categories": ["engineering"]}
        assert chunk.chunk_index == 0
        # Markdown carries no Docling provenance, so there is no page anchor.
        assert chunk.page is None

    @patch("shared.core.processor._convert_via_docling")
    def test_chunk_documents_large_documents_with_headings(
        self, mock_convert, tmp_path
    ):
        """Test that two large documents with multiple headings result in more than 2 chunks."""
        doc1_path = tmp_path / "doc1.md"
        doc1_path.touch()
        doc2_path = tmp_path / "doc2.md"
        doc2_path.touch()

        mock_convert.side_effect = [
            _build_docling_doc(
                "doc1",
                [
                    (
                        "Main Document 1",
                        "This is the introduction to the first document.",
                    ),
                    (
                        "Section 1",
                        "Content for section 1 with more detailed information. Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.",
                    ),
                    (
                        "Section 2",
                        "Content for section 2 with additional details. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.",
                    ),
                    (
                        "Section 3",
                        "More content here. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur.",
                    ),
                ],
            ),
            _build_docling_doc(
                "doc2",
                [
                    ("Main Document 2", "Introduction to the second document."),
                    (
                        "Chapter 1",
                        "Extensive content for chapter 1. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum. Sed ut perspiciatis unde omnis iste natus error sit voluptatem accusantium doloremque.",
                    ),
                    (
                        "Chapter 2",
                        "More content in chapter 2. Laudantium, totam rem aperiam, eaque ipsa quae ab illo inventore veritatis et quasi architecto beatae vitae dicta sunt explicabo.",
                    ),
                    (
                        "Chapter 3",
                        "Final chapter content. Nemo enim ipsam voluptatem quia voluptas sit aspernatur aut odit aut fugit, sed quia consequuntur magni dolores.",
                    ),
                ],
            ),
        ]

        documents = [
            make_document_info(str(doc1_path), "doc1.md"),
            make_document_info(str(doc2_path), "doc2.md"),
        ]
        result = chunk_documents(documents)

        assert len(result) > 2
        assert all(isinstance(chunk.text, str) for chunk in result)
        assert all(len(chunk.text) > 0 for chunk in result)

    @patch("shared.core.processor._convert_via_docling")
    def test_dropped_connection_skips_doc_and_continues(self, mock_convert, tmp_path):
        """A Docling worker OOM (RemoteProtocolError) skips that doc, not the run."""
        killer_path = tmp_path / "killer.md"
        killer_path.touch()
        ok_path = tmp_path / "ok.md"
        ok_path.touch()

        # First doc drops the connection mid-request; second converts fine.
        mock_convert.side_effect = [
            httpx.RemoteProtocolError("Server disconnected without sending a response."),
            _build_docling_doc("ok", [("OK", "This document converts fine.")]),
        ]

        documents = [
            make_document_info(str(killer_path), "killer.md"),
            make_document_info(str(ok_path), "ok.md"),
        ]
        result = chunk_documents(documents, docling_failure_recovery_wait=0)

        assert mock_convert.call_count == 2
        assert len(result) >= 1
        assert all(chunk.document.filename == "ok.md" for chunk in result)


def _stub_chunk(*page_groups: list[int | None]) -> SimpleNamespace:
    """Build a chunk stub matching Docling's ``meta.doc_items[].prov[].page_no``.

    Each argument is one ``doc_item``, given as the list of ``page_no`` values of
    its provenance entries (use ``[]`` for an item without provenance).
    """
    doc_items = [
        SimpleNamespace(prov=[SimpleNamespace(page_no=p) for p in pages])
        for pages in page_groups
    ]
    return SimpleNamespace(meta=SimpleNamespace(doc_items=doc_items))


class TestChunkStartPage:
    """Test suite for the _chunk_start_page provenance helper."""

    def test_returns_min_page_across_items(self):
        """A chunk spanning several pages anchors to the page it starts on."""
        chunk = _stub_chunk([5, 6], [4], [7])
        assert _chunk_start_page(chunk) == 4

    def test_single_page(self):
        assert _chunk_start_page(_stub_chunk([3])) == 3

    def test_no_provenance_returns_none(self):
        """Pageless formats (e.g. Markdown) have empty prov -> no page."""
        assert _chunk_start_page(_stub_chunk([], [])) is None

    def test_no_meta_returns_none(self):
        """Defensive: a chunk without meta must not raise."""
        assert _chunk_start_page(SimpleNamespace()) is None
        assert _chunk_start_page(SimpleNamespace(meta=None)) is None
