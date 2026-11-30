"""Tests for the per-source DAG assembler (scripts/assemble_dags.py).

Covers the import-rewrite + the post-rewrite guard: every shared import in an
assembled package must be qualified under ``<source>.`` and no reference to the
canonical top-level names (shared/modules) or the ``data_ingestion`` package may
remain — otherwise it would fail or silently mis-resolve at DAG-parse time.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DAGS_SRC = ROOT / "src" / "data_ingestion" / "dags"
_SCRIPT = ROOT / "scripts" / "assemble_dags.py"

# Load assemble_dags.py (it lives under scripts/, not on the package path).
_spec = importlib.util.spec_from_file_location("assemble_dags", _SCRIPT)
assert _spec and _spec.loader
assemble_dags = importlib.util.module_from_spec(_spec)
sys.modules["assemble_dags"] = assemble_dags
_spec.loader.exec_module(assemble_dags)

FOREIGN_TOPLEVEL = {"shared", "modules", "data_ingestion"}


def _absolute_top_level_imports(py: Path) -> list[str]:
    tree = ast.parse(py.read_text(encoding="utf-8"))
    mods: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.append(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            mods.extend(a.name.split(".")[0] for a in node.names)
    return mods


@pytest.mark.parametrize("source", list(assemble_dags.SOURCES))
def test_assembled_package_has_no_foreign_imports(source: str, tmp_path: Path) -> None:
    """Every source assembles cleanly and contains no un-rewritten imports."""
    pkg_root = assemble_dags.assemble(source, DAGS_SRC, tmp_path)

    offenders = {
        f"{py.relative_to(pkg_root)}: {mod}"
        for py in pkg_root.rglob("*.py")
        for mod in _absolute_top_level_imports(py)
        if mod in FOREIGN_TOPLEVEL
    }
    assert not offenders, (
        f"assembled '{source}' still has flat/foreign imports: {sorted(offenders)}"
    )


def test_validate_rewritten_rejects_unqualified_import(tmp_path: Path) -> None:
    """The guard must fail the build when an import escapes the rewrite."""
    pkg_root = tmp_path / "bookstack"
    pkg_root.mkdir()
    # Simulate a fallback import that the rewrite failed to qualify.
    (pkg_root / "leaky.py").write_text(
        "from data_ingestion.dags.shared.core.models import DocumentInfo\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit, match="not.*qualified"):
        assemble_dags.validate_rewritten(pkg_root, "bookstack")
