"""Guard: every third-party import in the DAG runtime tree must be declared in
``requirements-dags.txt`` (the deployed Airflow/DAG-image runtime set).

Why this exists
---------------
The per-source DAG images (``Dockerfile.dags``) are tiny and carry no Python
dependencies; the deployed runtime deps live only in the base image
(``Dockerfile``), installed from ``requirements-dags.txt``. A DAG change does NOT
rebuild the base image (by design). So if a DAG starts importing a new
third-party package without it being added to the runtime set, the DAG image
builds and ships fine and the failure only surfaces as an ImportError at
DAG-parse time in production.

This test turns that silent, production-only failure into a fast, deterministic
CI failure: it runs in every pipeline (incl. the per-source DAG pipelines), so a
missing runtime dependency is caught before merge.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

# data-ingestion/ (this file is tests/unit/test_*.py)
ROOT = Path(__file__).resolve().parents[2]
DAGS_DIR = ROOT / "src" / "data_ingestion" / "dags"
REQUIREMENTS = ROOT / "requirements-dags.txt"

# Provided by the apache/airflow base image, not by requirements-dags.txt.
BASE_PROVIDED = {"airflow"}
# Local packages of the DAG tree, never PyPI dists: the root-anchored names used
# in the Airflow context, plus the project's own distribution name used in the
# FastAPI-context fallback imports (``from data_ingestion.dags.shared... import``).
LOCAL = {"shared", "modules", "data_ingestion"}


def _normalize(name: str) -> str:
    """PEP 503-ish normalization: lowercase, treat '_' and '-' the same.

    Also maps the few import names whose top-level module differs from the
    distribution name only by an underscore/hyphen (e.g. ``docling_core`` ->
    ``docling-core``, ``qdrant_client`` -> ``qdrant-client``).
    """
    return name.replace("_", "-").lower()


def _declared_distributions() -> set[str]:
    declared: set[str] = set()
    for raw in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        # Strip extras and version/marker specifiers: "docling-core[chunking]>=2" -> "docling-core"
        name = line.split("[")[0].split("=")[0].split(">")[0].split("<")[0]
        name = name.split("~")[0].split("!")[0].split(";")[0].strip()
        if name:
            declared.add(_normalize(name))
    return declared


def _dag_thirdparty_imports() -> dict[str, list[str]]:
    """Map each third-party top-level import to the files that use it."""
    stdlib = sys.stdlib_module_names
    found: dict[str, list[str]] = {}
    for py in sorted(DAGS_DIR.rglob("*.py")):
        tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
        for node in ast.walk(tree):
            top: str | None = None
            if isinstance(node, ast.Import):
                for alias in node.names:
                    mod = alias.name.split(".")[0]
                    if _is_thirdparty(mod, stdlib):
                        found.setdefault(mod, []).append(py.name)
                continue
            if isinstance(node, ast.ImportFrom):
                if node.level:  # relative import, always local
                    continue
                if node.module:
                    top = node.module.split(".")[0]
            if top and _is_thirdparty(top, stdlib):
                found.setdefault(top, []).append(py.name)
    return found


def _is_thirdparty(mod: str, stdlib: frozenset[str]) -> bool:
    return mod not in stdlib and mod not in LOCAL and mod not in BASE_PROVIDED


def test_dag_imports_are_declared_in_requirements_dags() -> None:
    assert DAGS_DIR.is_dir(), f"DAG tree not found at {DAGS_DIR}"
    assert REQUIREMENTS.is_file(), f"missing {REQUIREMENTS}"

    declared = _declared_distributions()
    imports = _dag_thirdparty_imports()

    missing = {
        mod: sorted(set(files))
        for mod, files in imports.items()
        if _normalize(mod) not in declared
    }

    assert not missing, (
        "DAG runtime imports not declared in requirements-dags.txt — the deployed "
        "base image would not contain them, causing an ImportError at DAG-parse "
        "time in production. Add them to requirements-dags.txt (which rebuilds the "
        "base image):\n"
        + "\n".join(f"  - {mod}  (imported in: {', '.join(files)})"
                    for mod, files in sorted(missing.items()))
    )
