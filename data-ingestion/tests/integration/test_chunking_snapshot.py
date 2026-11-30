"""Snapshot-Tests fuer die Chunk-Ausgabe.

Zweck: die Ergebnisse des Chunkings festnageln. Aendert jemand etwas am
Chunker (Serializer, merge_peers, max_tokens, docling-core-Version), schlaegt
der Test mit einem lesbaren Diff an. Entweder war die Aenderung ein Fehler,
oder sie ist gewollt/besser und der Snapshot wird bewusst aktualisiert.

Die Snapshots liegen als lesbare .txt unter ``_snapshots/`` und zeigen direkt,
wie die Chunks am Ende aussehen.

Die Testdokumente sind bewusst gross und aus VIELEN unterschiedlichen Absaetzen
aufgebaut (nicht ein Block wiederholten Texts), damit Splits an Absatzgrenzen
statt mitten im Satz passieren und die Chunks unterscheidbar sind. So bildet der
Snapshot reale Docling-Ausgabe realistisch nach. Der Inhalt ist deterministisch
zusammengesetzt (kein Zufall), damit die Snapshots stabil bleiben.

Ablauf:
- Erster Lauf (oder fehlender Snapshot): der Test erzeugt die Snapshot-Datei
  und schlaegt einmalig fehl mit dem Hinweis, sie zu pruefen und zu committen.
- Danach vergleicht der Test die Chunk-Ausgabe gegen den committeten Snapshot.
- Gewollte Aenderung uebernehmen: einmal mit ``UPDATE_SNAPSHOTS=1`` laufen lassen.

Alles laeuft in-process: die Docling-Konvertierung wird gemockt, ein
synthetisches DoclingDocument geht durch den echten ``chunk_documents``-Pfad.
Kein Docling-Server, kein Qdrant, kein LiteLLM noetig (nur tiktoken).

Chunks ansehen ohne Assertions:  pytest tests/integration/test_chunking_snapshot.py -s
"""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from docling_core.types.doc import TableCell, TableData
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel
from shared.core.models import DocumentInfo
from shared.core.processor import chunk_documents

SNAPSHOT_DIR = Path(__file__).parent / "_snapshots"
UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"


# --------------------------------------------------------------------------- #
# Deterministischer, VIELFAELTIGER Inhalt (Baubranche). 30 distinkte Saetze,
# aus denen sich unterscheidbare Absaetze zusammensetzen. Kein Zufall.
# --------------------------------------------------------------------------- #
_SENTENCES = [
    "Das Baugrundstueck liegt an einem leicht abfallenden Suedhang mit guter Verkehrsanbindung.",
    "Die Erschliessung erfolgt ueber eine bestehende Gemeindestrasse an der noerdlichen Grenze.",
    "Der Baugrund besteht laut Gutachten aus tragfaehigem Kies ueber einer Moraeneschicht.",
    "Das Grundwasser wurde bei acht Metern unter Gelaendeoberkante festgestellt.",
    "Die Gruendung ist als Flachgruendung mit durchgehender Bodenplatte geplant.",
    "Der Rohbau wird in Stahlbeton mit tragenden Kalksandsteinwaenden ausgefuehrt.",
    "Die Geschossdecken sind als Ortbetondecken mit vierundzwanzig Zentimetern Staerke vorgesehen.",
    "Das Dach wird als geneigtes Satteldach mit hinterluefteter Ziegeleindeckung erstellt.",
    "Die Fassade erhaelt ein Waermedaemmverbundsystem mit mineralischem Oberputz.",
    "Die Fenster werden als dreifach verglaste Holz-Aluminium-Elemente eingebaut.",
    "Die Waermeversorgung erfolgt ueber eine Sole-Wasser-Waermepumpe mit Erdsonden.",
    "Eine kontrollierte Wohnraumlueftung mit Waermerueckgewinnung ist vorgesehen.",
    "Die Elektroinstallation wird mit Vorbereitung fuer Photovoltaik ausgefuehrt.",
    "Auf dem Dach ist eine Photovoltaikanlage mit zwoelf Kilowatt Peak eingeplant.",
    "Die Sanitaerobjekte entsprechen der mittleren Ausstattungskategorie.",
    "Saemtliche Nassraeume erhalten eine Verbundabdichtung unter den keramischen Belaegen.",
    "Die Innenwaende werden verputzt, gespachtelt und mit Dispersionsfarbe gestrichen.",
    "Als Bodenbelag ist in den Wohnraeumen mehrschichtiges Parkett vorgesehen.",
    "Der Schallschutz zwischen den Wohneinheiten erfuellt die erhoehten Anforderungen.",
    "Die Aussenanlagen umfassen Zufahrt, Besucherstellplaetze und eine begruente Flaeche.",
    "Fuer die Regenwasserbewirtschaftung ist eine Versickerungsmulde vorgesehen.",
    "Die Tiefgarage bietet Platz fuer vierundzwanzig Fahrzeuge samt Ladeinfrastruktur.",
    "Der Bauzeitenplan sieht Baubeginn im Fruehjahr und Fertigstellung nach achtzehn Monaten vor.",
    "Die Vergabe der Gewerke erfolgt in Einzellosen nach oeffentlicher Ausschreibung.",
    "Die Bauleitung uebernimmt die Koordination saemtlicher Nachunternehmer vor Ort.",
    "Aenderungswuensche des Bauherrn werden ueber ein Nachtragsmanagement erfasst.",
    "Die Qualitaetssicherung erfolgt durch Begehungen und dokumentierte Zwischenabnahmen.",
    "Vor Bezug wird eine gemeinsame Schlussabnahme mit Mangelprotokoll durchgefuehrt.",
    "Die Gewaehrleistungsfristen richten sich nach den vertraglich vereinbarten Bedingungen.",
    "Alle Ausfuehrungen entsprechen den anerkannten Regeln der Technik und den Normen.",
]

_GEWERKE = [
    "Rohbau", "Ausbau", "Dach", "Fassade",
    "Elektro", "Sanitaer", "Heizung", "Aussenanlagen",
]


class _Cursor:
    """Zieht Saetze fortlaufend aus dem Pool ohne Wiederholung und ohne Wrap.

    Dadurch hat innerhalb eines Dokuments jeder Absatz und damit jeder Chunk
    distinkten Inhalt. Pro Builder eine eigene Instanz. Ein Dokument darf nicht
    mehr Saetze ziehen als der Pool hat.
    """

    def __init__(self) -> None:
        self._i = 0

    def paragraph(self, n_sentences: int) -> str:
        out = [_SENTENCES[self._i + k] for k in range(n_sentences)]
        self._i += n_sentences
        return " ".join(out)


def _section(doc: DoclingDocument, cur: "_Cursor", heading: str, n_paras: int, per: int = 4):
    """Ueberschrift plus mehrere unterscheidbare Absaetze (je ein Text-Element)."""
    doc.add_heading(text=heading)
    for _ in range(n_paras):
        doc.add_text(label=DocItemLabel.PARAGRAPH, text=cur.paragraph(per))


def _table_data(grid: list[list[str]]) -> TableData:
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


def _positions_table(n_rows: int) -> TableData:
    grid = [["Pos", "Gewerk", "Beschreibung", "Betrag"]]
    for i in range(n_rows):
        gewerk = _GEWERKE[i % len(_GEWERKE)]
        grid.append(
            [
                f"{i:03d}",
                gewerk,
                f"Leistungsposition {i} im Gewerk {gewerk} gemaess Leistungsverzeichnis.",
                f"{1000 + i * 137} EUR",
            ]
        )
    return _table_data(grid)


# --------------------------------------------------------------------------- #
# Grosse, realistische DoclingDocuments (viele distinkte Absaetze)
# --------------------------------------------------------------------------- #
def _doc_projektblatt() -> DoclingDocument:
    doc = DoclingDocument(name="projektblatt")
    cur = _Cursor()
    doc.add_title("Projekt Musterhaus Musterstadt")
    doc.add_text(label=DocItemLabel.PARAGRAPH, text=cur.paragraph(3))
    doc.add_text(label=DocItemLabel.PARAGRAPH, text=cur.paragraph(3))
    doc.add_heading(text="Stammdaten")
    doc.add_table(
        data=_table_data(
            [
                ["Feld", "Wert"],
                ["Bauherr", "Beispiel Bau AG"],
                ["Ort", "Musterstadt"],
                ["Region", "Musterland"],
                ["Objektart", "Mehrfamilienhaus"],
                ["Wohneinheiten", "18"],
                ["Baujahr", "2024"],
                ["Budget", "1.200.000 EUR"],
            ]
        )
    )
    _section(doc, cur, "Lage und Baugrund", n_paras=2, per=4)
    _section(doc, cur, "Bauausfuehrung", n_paras=4, per=4)
    return doc


def _doc_langer_bericht() -> DoclingDocument:
    doc = DoclingDocument(name="langer_bericht")
    cur = _Cursor()
    doc.add_title("Baubeschreibung Projekt Musterhaus")
    _section(doc, cur, "Grundlagen", n_paras=2, per=3)
    _section(doc, cur, "Rohbau", n_paras=2, per=3)
    _section(doc, cur, "Ausbau und Technik", n_paras=2, per=3)
    _section(doc, cur, "Aussenanlagen", n_paras=2, per=3)
    _section(doc, cur, "Ausfuehrung und Abnahme", n_paras=2, per=3)
    return doc


def _doc_grosse_tabelle() -> DoclingDocument:
    doc = DoclingDocument(name="grosse_tabelle")
    cur = _Cursor()
    doc.add_title("Positionsliste Leistungsverzeichnis")
    doc.add_text(label=DocItemLabel.PARAGRAPH, text=cur.paragraph(4))
    doc.add_table(data=_positions_table(50))
    return doc


def _doc_gemischt() -> DoclingDocument:
    doc = DoclingDocument(name="gemischt")
    cur = _Cursor()
    doc.add_title("Projekt Wohn- und Gewerbebau")
    doc.add_heading(text="Stammdaten")
    doc.add_text(label=DocItemLabel.PARAGRAPH, text=cur.paragraph(4))
    doc.add_table(
        data=_table_data(
            [
                ["Feld", "Wert"],
                ["Bauherr", "Beispiel Bau AG"],
                ["Ort", "Musterstadt"],
                ["Objektart", "Gewerbe und Wohnen"],
                ["Budget", "2.400.000 EUR"],
            ]
        )
    )
    _section(doc, cur, "Ausfuehrung", n_paras=3, per=4)
    _section(doc, cur, "Abnahme", n_paras=2, per=4)
    return doc


DOCS = {
    "projektblatt": _doc_projektblatt,
    "langer_bericht": _doc_langer_bericht,
    "grosse_tabelle": _doc_grosse_tabelle,
    "gemischt": _doc_gemischt,
}


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _make_info() -> DocumentInfo:
    return DocumentInfo(
        file_path="unused-because-docling-is-mocked.md",
        external_id="snapshot-doc",
        filename="doc.md",
        display_name="Doc",
        collection="test-collection",
        source="https://example.com",
        metadata={},
    )


def _render(chunks) -> str:
    parts = [f"chunks: {len(chunks)}", ""]
    for i, c in enumerate(chunks):
        parts.append(f"===== chunk {i} (chunk_index={c.chunk_index}) =====")
        parts.append(c.text)
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _produce(build) -> str:
    with patch("shared.core.processor._convert_via_docling", return_value=build()):
        chunks = chunk_documents([_make_info()])
    return _render(chunks)


# --------------------------------------------------------------------------- #
# Test
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", list(DOCS))
def test_chunking_output_matches_snapshot(name):
    actual = _produce(DOCS[name])

    print(f"\n########## {name} ##########\n{actual}")

    path = SNAPSHOT_DIR / f"{name}.txt"

    if UPDATE or not path.exists():
        SNAPSHOT_DIR.mkdir(exist_ok=True)
        path.write_text(actual, encoding="utf-8")
        if UPDATE:
            return
        pytest.fail(
            f"Snapshot '{name}' wurde neu erzeugt unter {path}. "
            "Bitte Inhalt pruefen und committen, dann Test erneut ausfuehren."
        )

    expected = path.read_text(encoding="utf-8")
    assert actual == expected, (
        f"Chunking-Ausgabe fuer '{name}' weicht vom Snapshot ab.\n"
        "Ist die Aenderung gewollt/besser, Snapshot mit UPDATE_SNAPSHOTS=1 neu erzeugen.\n\n"
        f"--- erwartet (Snapshot) ---\n{expected}\n"
        f"--- tatsaechlich ---\n{actual}"
    )
