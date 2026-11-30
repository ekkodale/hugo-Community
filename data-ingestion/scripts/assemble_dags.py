#!/usr/bin/env python3
"""Assemble a self-contained per-source Airflow DAG package.

The canonical DAG tree (``src/data_ingestion/dags``) imports shared/source code
via root-anchored paths (``from shared.config import ...``,
``from shared.core.models import ...``, ``from modules.<source>.task import ...``).
This only works because Airflow puts the DAGs-folder root on ``sys.path``.

For the split-image setup each data source ships as its own tiny image whose
files are copied into ``/opt/airflow/dags/<source>/`` at runtime. To keep the
package self-contained (and avoid collisions between the duplicated ``shared``
package of different sources) this script copies the source-specific files plus a
private copy of the shared layer into ``<out>/<source>/`` and rewrites the
top-level ``shared`` / ``modules`` imports to be qualified under the ``<source>``
package (e.g. ``from bookstack.shared.core.models import ...``).

The canonical tree in the repo is never modified — duplication only ever exists
in the built image / runtime volume, which keeps the test suite (which imports
``data_ingestion.dags.core.*``) working unchanged.
"""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import sys
from pathlib import Path

# Shared layer — the whole shared/ package is copied into *every* source image
# (config + core/{models,processor,utils,handlers} + tasks/{processor,context_handlers}).
# The local-only utilities under modules/local/ are deliberately NOT shared.
SHARED: list[str] = [
    "shared",
]

# Source-specific files / directories, relative to the canonical dags root.
# Each source ships its loose pipeline file plus its own modules/<source>/ package
# (core/ logic + task.py wrapper). modules/local/ is never assembled.
SOURCES: dict[str, list[str]] = {
    "bookstack": [
        "bookstack_pipeline.py",
        "modules/bookstack",
    ],
    "sharepoint": [
        "sharepoint_pipeline.py",
        "modules/sharepoint",
    ],
}

# Shared/source modules are imported two ways in the canonical tree: root-anchored
# (``from shared...`` / ``from modules...``) in the Airflow context, and
# package-qualified (``from data_ingestion.dags.shared...``) in the FastAPI-context
# fallback branches. Normalize the package-qualified form to the root-anchored one
# first, then re-root the two top-level names under the source package.
# ``\b`` guards against partial matches.
_PKG_PREFIX_RE = re.compile(r"^(\s*(?:from|import)\s+)data_ingestion\.dags\.")
_FROM_RE = re.compile(r"^(\s*from\s+)(shared|modules)(\b)")
_IMPORT_RE = re.compile(r"^(\s*import\s+)(shared|modules)(\b)")


def rewrite_imports(text: str, source: str) -> str:
    """Qualify top-level shared/modules imports under the source package.

    Also normalizes the ``data_ingestion.dags.<name>`` form (used in the
    FastAPI-context fallback imports) to ``<source>.<name>`` so the assembled
    package never references the non-existent ``data_ingestion`` package.
    """
    lines = []
    for line in text.splitlines(keepends=True):
        line = _PKG_PREFIX_RE.sub(r"\g<1>", line)
        line = _FROM_RE.sub(rf"\g<1>{source}.\g<2>\g<3>", line)
        line = _IMPORT_RE.sub(rf"\g<1>{source}.\g<2>\g<3>", line)
        lines.append(line)
    return "".join(lines)


_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")


def copy_item(src_root: Path, rel: str, dest_root: Path) -> None:
    src = src_root / rel
    if not src.exists():
        raise SystemExit(f"error: expected path missing in source tree: {rel}")
    dest = dest_root / rel
    if src.is_dir():
        shutil.copytree(src, dest, dirs_exist_ok=True, ignore=_IGNORE)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def ensure_init(pkg_root: Path) -> None:
    """Make every directory (incl. the package root) a regular package."""
    dirs = [pkg_root, *(p for p in pkg_root.rglob("*") if p.is_dir())]
    for d in dirs:
        if d.name == "__pycache__":
            continue
        init = d / "__init__.py"
        if not init.exists():
            init.write_text("", encoding="utf-8")


def rewrite_tree(pkg_root: Path, source: str) -> None:
    for py in pkg_root.rglob("*.py"):
        original = py.read_text(encoding="utf-8")
        rewritten = rewrite_imports(original, source)
        if rewritten != original:
            py.write_text(rewritten, encoding="utf-8")


# After rewriting, no module in the assembled package may still reference the
# canonical top-level names (shared/modules) or the data_ingestion package — every
# such import must be qualified under <source>. Anything left over is an import
# the rewrite did not match and would fail (or silently mis-resolve) at runtime.
_FOREIGN_TOPLEVEL = {"shared", "modules", "data_ingestion"}


def _absolute_imported_modules(tree: ast.AST) -> list[str]:
    """Top-level module names of all absolute imports in a parsed module."""
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.append(node.module)
        elif isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
    return modules


def validate_rewritten(pkg_root: Path, source: str) -> None:
    """Fail the build if any import escaped the source-qualifying rewrite."""
    offenders: list[str] = []
    for py in sorted(pkg_root.rglob("*.py")):
        tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
        for mod in _absolute_imported_modules(tree):
            if mod.split(".")[0] in _FOREIGN_TOPLEVEL:
                offenders.append(f"{py.relative_to(pkg_root)}: {mod}")
    if offenders:
        raise SystemExit(
            f"error: assembled '{source}' package has imports that were not "
            f"qualified under '{source}.' (the rewrite did not match them; they "
            f"would fail or mis-resolve at runtime):\n  " + "\n  ".join(offenders)
        )


def assemble(source: str, src_root: Path, out_root: Path) -> Path:
    if source not in SOURCES:
        raise SystemExit(
            f"error: unknown source '{source}'. Known: {', '.join(SOURCES)}"
        )
    pkg_root = out_root / source
    if pkg_root.exists():
        shutil.rmtree(pkg_root)
    pkg_root.mkdir(parents=True)

    for rel in SHARED + SOURCES[source]:
        copy_item(src_root, rel, pkg_root)

    ensure_init(pkg_root)
    rewrite_tree(pkg_root, source)
    validate_rewritten(pkg_root, source)

    # Only the pipeline module defines DAGs; skip parsing the support packages
    # (glob syntax, the [core] dag_ignore_file_syntax default).
    (pkg_root / ".airflowignore").write_text(
        "__init__.py\nshared/\nmodules/\n", encoding="utf-8"
    )
    return pkg_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        required=True,
        help=f"data source to assemble, or 'all'. Known: {', '.join(SOURCES)}",
    )
    parser.add_argument(
        "--src",
        type=Path,
        default=Path(__file__).resolve().parent.parent
        / "src"
        / "data_ingestion"
        / "dags",
        help="path to the canonical (flat) dags root",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="output directory; the package is written to <out>/<source>/",
    )
    args = parser.parse_args(argv)

    if not args.src.is_dir():
        raise SystemExit(f"error: --src is not a directory: {args.src}")

    sources = list(SOURCES) if args.source == "all" else [args.source]
    for source in sources:
        pkg_root = assemble(source, args.src, args.out)
        file_count = sum(1 for _ in pkg_root.rglob("*.py"))
        print(f"assembled {source}: {file_count} .py files -> {pkg_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
