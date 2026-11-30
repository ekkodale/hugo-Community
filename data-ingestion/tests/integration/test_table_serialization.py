"""Regression tests for the chunking behaviour in ``chunk_documents``.

The focus is the structure-preserving chunking that feeds Qdrant:

* Tables must be serialized as Markdown (configured in ``_build_chunker`` via
  ``MarkdownTableSerializer``) instead of Docling's default triplet notation
  ("column, ... = value"), which linearizes tables and destroys the structure
  the VLM pipeline extracted.
* Heading context is carried into the chunk text.
* Inline base64 images are stripped before chunking.
* A failed Docling conversion skips the document instead of crashing the task.
* Per-document metadata and chunk indices are preserved.

All tests run fully in-process: the Docling conversion is mocked and a
synthetic DoclingDocument is sent through the real ``chunk_documents`` path,
so no Docling server, PDF, or VLM is required.

Run with ``pytest -s`` to see the input/output of each test on the console.
"""

import re
from unittest.mock import patch

from docling_core.types.doc import TableCell, TableData
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel
from shared.core.models import DocumentInfo
from shared.core.processor import chunk_documents


# --------------------------------------------------------------------------- #
# Console output helper (visible with `pytest -s`)
# --------------------------------------------------------------------------- #
def _dump(title: str, input_desc: str, chunks) -> None:
    bar = "=" * 78
    print(f"\n{bar}\n{title}\n{bar}")
    print("INPUT:")
    for line in input_desc.strip("\n").splitlines():
        print(f"    {line}")
    print(f"OUTPUT ({len(chunks)} chunk(s)):")
    for i, c in enumerate(chunks):
        print(f"  --- chunk {i} (chunk_index={c.chunk_index}) ---")
        for line in c.text.splitlines():
            print(f"    {line}")
    print(bar)


# --------------------------------------------------------------------------- #
# Builders for synthetic DoclingDocuments
# --------------------------------------------------------------------------- #
def _table_data(grid: list[list[str]]) -> TableData:
    """Turn a row-major grid (first row = header) into Docling TableData."""
    num_cols = max(len(row) for row in grid)
    cells = []
    for r, row in enumerate(grid):
        for c, val in enumerate(row):
            cells.append(
                TableCell(
                    text=val,
                    row_span=1,
                    col_span=1,
                    start_row_offset_idx=r,
                    end_row_offset_idx=r + 1,
                    start_col_offset_idx=c,
                    end_col_offset_idx=c + 1,
                    column_header=(r == 0),
                )
            )
    return TableData(num_rows=len(grid), num_cols=num_cols, table_cells=cells)


def _build_doc_with_table() -> DoclingDocument:
    """Project-sheet-like document: title plus one small table."""
    doc = DoclingDocument(name="projektblatt")
    doc.add_title("Projekt Musterhaus Musterstadt")
    doc.add_table(
        data=_table_data(
            [
                ["Feld", "Wert"],
                ["Bauherr", "Beispiel Bau AG"],
                ["Ort", "Musterstadt"],
                ["Baujahr", "2024"],
            ]
        )
    )
    return doc


def _build_doc_with_two_tables() -> DoclingDocument:
    doc = DoclingDocument(name="zwei-tabellen")
    doc.add_title("Projekt Doppeltabelle")
    doc.add_heading(text="Stammdaten")
    doc.add_table(
        data=_table_data([["Feld", "Wert"], ["Bauherr", "Beispiel Bau AG"], ["Ort", "Musterstadt"]])
    )
    doc.add_heading(text="Kosten")
    doc.add_table(
        data=_table_data([["Posten", "Betrag"], ["Rohbau", "120000"], ["Dach", "45000"]])
    )
    return doc


def _build_doc_with_large_table(rows: int = 60) -> DoclingDocument:
    doc = DoclingDocument(name="grosse-tabelle")
    doc.add_title("Positionsliste")
    grid = [["Position", "Beschreibung", "Betrag"]]
    for i in range(rows):
        grid.append([f"Pos-{i:03d}", f"Leistungsbeschreibung Zeile {i}", f"{1000 + i}"])
    doc.add_table(data=_table_data(grid))
    return doc


def _build_doc_with_sections(sections: list[tuple[str, str]]) -> DoclingDocument:
    doc = DoclingDocument(name="sections")
    for heading, body in sections:
        doc.add_heading(text=heading)
        doc.add_text(label=DocItemLabel.PARAGRAPH, text=body)
    return doc


def _build_doc_with_text(text: str) -> DoclingDocument:
    doc = DoclingDocument(name="text")
    doc.add_title("Dokument")
    doc.add_text(label=DocItemLabel.PARAGRAPH, text=text)
    return doc


def _make_document_info(
    file_path: str, external_id: str = "doc-001", metadata: dict | None = None
) -> DocumentInfo:
    return DocumentInfo(
        file_path=file_path,
        external_id=external_id,
        filename="projektblatt.md",
        display_name="Projektblatt",
        collection="test-collection",
        source="https://example.com",
        metadata=metadata or {},
    )


def _write_source(tmp_path, name: str = "doc.md") -> str:
    """The source file is only read by the (mocked) Docling call, but create
    it anyway so the setup mirrors a real ingestion."""
    p = tmp_path / name
    p.write_text("# placeholder")
    return str(p)


# --------------------------------------------------------------------------- #
# Table serialization
# --------------------------------------------------------------------------- #
class TestTableSerialization:
    """Tables survive chunking as Markdown, not linearized triplets."""

    @patch("shared.core.processor._convert_via_docling")
    def test_table_serialized_as_markdown(self, mock_convert, tmp_path):
        mock_convert.return_value = _build_doc_with_table()

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "TABLE -> MARKDOWN",
            "Titel: Projekt Musterhaus Musterstadt\n"
            "Tabelle Feld/Wert: Bauherr=Beispiel Bau AG, Ort=Musterstadt, Baujahr=2024",
            chunks,
        )

        assert "|" in full_text, "expected Markdown table pipes in chunk text"
        assert "---" in full_text, "expected Markdown separator row in chunk text"
        assert "Beispiel Bau AG" in full_text and "Musterstadt" in full_text

    @patch("shared.core.processor._convert_via_docling")
    def test_table_not_linearized_to_triplets(self, mock_convert, tmp_path):
        mock_convert.return_value = _build_doc_with_table()

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "TABLE -> NO TRIPLET LINEARIZATION",
            "Titel: Projekt Musterhaus Musterstadt\n"
            "Tabelle Feld/Wert: Bauherr=Beispiel Bau AG, Ort=Musterstadt, Baujahr=2024\n"
            "Erwartung: KEIN '= Beispiel Bau AG' / '= Musterstadt' im Output",
            chunks,
        )

        assert "= Beispiel Bau AG" not in full_text, "table was linearized (triplet notation)"
        assert "= Musterstadt" not in full_text, "table was linearized (triplet notation)"

    @patch("shared.core.processor._convert_via_docling")
    def test_multiple_tables_all_markdown(self, mock_convert, tmp_path):
        """Every table in a document is serialized as Markdown."""
        mock_convert.return_value = _build_doc_with_two_tables()

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "MULTIPLE TABLES -> ALL MARKDOWN",
            "Titel: Projekt Doppeltabelle\n"
            "Tabelle 1 (Stammdaten): Bauherr=Beispiel Bau AG, Ort=Musterstadt\n"
            "Tabelle 2 (Kosten): Rohbau=120000, Dach=45000",
            chunks,
        )

        # Values from both tables survive ...
        for value in ("Beispiel Bau AG", "Musterstadt", "120000", "45000"):
            assert value in full_text, f"missing table value: {value}"
        # ... and neither table is linearized.
        assert "= Beispiel Bau AG" not in full_text
        assert "= 120000" not in full_text
        assert full_text.count("---") >= 2, "expected a separator row per table"

    @patch("shared.core.processor._convert_via_docling")
    def test_large_table_keeps_all_values_and_markdown(self, mock_convert, tmp_path):
        """A table larger than the token budget still stays Markdown and keeps
        all its data across the resulting chunks (header is repeated per chunk
        via ``repeat_table_header``)."""
        mock_convert.return_value = _build_doc_with_large_table(rows=60)

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "LARGE TABLE -> SPLIT + HEADER REPEAT",
            "Titel: Positionsliste\n"
            "Tabelle mit 60 Zeilen (Position/Beschreibung/Betrag), Pos-000..Pos-059\n"
            "Erwartung: >512 Tokens -> Split, Header pro Chunk wiederholt",
            chunks,
        )

        assert "|" in full_text
        # First and last row must both survive regardless of how it was split.
        assert "Pos-000" in full_text and "Pos-059" in full_text
        # If it was split, the header should appear in more than one chunk.
        if len(chunks) > 1:
            header_hits = sum(1 for c in chunks if "Position" in c.text)
            assert header_hits >= 2, "table header not repeated across chunks"
        # No invalid-Markdown gap (blank line) between a repeated header row and
        # its separator row. Guards the _normalize_chunk_markdown fix.
        for c in chunks:
            assert not re.search(
                r"\|[^\n]*\|\n[ \t]*\n\|[\s\-:|]+\|", c.text
            ), "blank line between table header and separator (invalid Markdown)"


# --------------------------------------------------------------------------- #
# Structure / context preservation
# --------------------------------------------------------------------------- #
class TestStructurePreservation:
    @patch("shared.core.processor._convert_via_docling")
    def test_heading_is_prepended_to_chunk(self, mock_convert, tmp_path):
        """The section heading is carried into the chunk text (contextualize)."""
        mock_convert.return_value = _build_doc_with_sections(
            [("Kostenübersicht", "Die Gesamtkosten betragen 165000 Euro.")]
        )

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "HEADING -> PREPENDED TO CHUNK",
            "Überschrift: Kostenübersicht\n"
            "Absatz: Die Gesamtkosten betragen 165000 Euro.\n"
            "Erwartung: Überschrift steht im Chunk-Text",
            chunks,
        )

        assert "Kostenübersicht" in full_text, "heading not carried into chunk"
        assert "Gesamtkosten" in full_text

    @patch("shared.core.processor._convert_via_docling")
    def test_distinct_sections_are_not_all_merged(self, mock_convert, tmp_path):
        """Sections under different headings stay separate (no single blob)."""
        sections = [
            ("Lage", "Das Projekt liegt in Musterstadt am See."),
            ("Bauherr", "Bauherr ist die Beispiel Bau AG aus Musterland."),
            ("Termine", "Baubeginn ist im Frühjahr 2024."),
            ("Budget", "Das Budget beträgt 1,2 Millionen Euro."),
        ]
        mock_convert.return_value = _build_doc_with_sections(sections)

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "DISTINCT SECTIONS -> NOT MERGED INTO ONE BLOB",
            "4 Sektionen mit eigenen Überschriften: Lage, Bauherr, Termine, Budget\n"
            "Erwartung: mehr als 1 Chunk, jede Überschrift erhalten",
            chunks,
        )

        assert len(chunks) >= 2, "distinct sections collapsed into one chunk"
        for heading, _ in sections:
            assert heading in full_text, f"section heading lost: {heading}"


# --------------------------------------------------------------------------- #
# Base64 image stripping
# --------------------------------------------------------------------------- #
class TestImageStripping:
    @patch("shared.core.processor._convert_via_docling")
    def test_base64_image_data_is_removed(self, mock_convert, tmp_path):
        payload = "iVBORw0KGgoAAAANSUhEUgAAAAUA1234567890"
        text = f"Vorschau: ![Grundriss](data:image/png;base64,{payload}) Ende."
        mock_convert.return_value = _build_doc_with_text(text)

        chunks = chunk_documents([_make_document_info(_write_source(tmp_path))])
        full_text = "\n".join(c.text for c in chunks)

        _dump(
            "BASE64 IMAGE -> STRIPPED BEFORE CHUNKING",
            "Absatz mit inline-Bild:\n"
            f"    Vorschau: ![Grundriss](data:image/png;base64,{payload[:16]}...) Ende.\n"
            "Erwartung: kein 'data:image' / kein base64-Payload, Prosa bleibt",
            chunks,
        )

        assert "data:image" not in full_text, "base64 image data reached the chunk"
        assert payload not in full_text, "base64 payload reached the chunk"
        # Surrounding prose is preserved.
        assert "Vorschau" in full_text and "Ende" in full_text


# --------------------------------------------------------------------------- #
# Conversion resilience & metadata
# --------------------------------------------------------------------------- #
class TestConversionResilience:
    @patch("shared.core.processor._convert_via_docling")
    def test_failed_document_is_skipped_not_raised(self, mock_convert, tmp_path):
        """A Docling failure on one document skips it; others still chunk."""
        mock_convert.side_effect = [
            RuntimeError("Docling conversion failed"),
            _build_doc_with_table(),
        ]

        docs = [
            _make_document_info(_write_source(tmp_path, "bad.md"), external_id="bad"),
            _make_document_info(_write_source(tmp_path, "good.md"), external_id="good"),
        ]
        # recovery_wait=0 so the test does not sleep after the simulated failure.
        chunks = chunk_documents(docs, docling_failure_recovery_wait=0.0)

        _dump(
            "DOCLING FAILURE -> SKIP, NOT CRASH",
            "Dokument 'bad'  -> Docling wirft RuntimeError (wird übersprungen)\n"
            "Dokument 'good' -> normale Tabelle (wird gechunkt)\n"
            "Erwartung: nur Chunks von 'good', kein Task-Abbruch",
            chunks,
        )

        assert len(chunks) >= 1, "good document produced no chunks"
        assert all(c.document.external_id == "good" for c in chunks)
        assert mock_convert.call_count == 2

    @patch("shared.core.processor._convert_via_docling")
    def test_metadata_and_chunk_index_are_carried(self, mock_convert, tmp_path):
        mock_convert.return_value = _build_doc_with_sections(
            [
                ("Lage", "Das Projekt liegt in Musterstadt."),
                ("Budget", "Das Budget beträgt 1,2 Millionen Euro."),
            ]
        )
        doc_info = _make_document_info(
            _write_source(tmp_path),
            external_id="meta-1",
            metadata={"categories": ["bau"], "region": "DE"},
        )

        chunks = chunk_documents([doc_info])

        _dump(
            "METADATA + CHUNK INDEX -> CARRIED PER CHUNK",
            "Dokument external_id=meta-1, metadata={'categories':['bau'],'region':'DE'}\n"
            "2 Sektionen: Lage, Budget\n"
            "Erwartung: chunk_index 0..n lückenlos, Metadaten an jedem Chunk",
            chunks,
        )

        assert len(chunks) >= 2
        # chunk_index is a contiguous 0-based sequence.
        assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
        # document metadata is attached to every chunk.
        for c in chunks:
            assert c.document.external_id == "meta-1"
            assert c.document.metadata == {"categories": ["bau"], "region": "DE"}
