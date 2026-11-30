"""Production-faithful DAG discovery guard for the per-source split-image layout.

Assembles every source into a simulated ``/opt/airflow/dags`` volume (all
packages side by side, exactly how the loader init-containers lay them out) and
runs Airflow's own ``DagBag`` over it — the same code path the production DAG
processor uses. This catches, before merge:

* import errors in the re-rooted ``<source>.shared`` / ``<source>.modules.<source>``
  layout (with all sources coexisting on ``sys.path``),
* DAG-discovery regressions (a source stops producing its DAG),
* ``.airflowignore`` regressions (a shared/modules support file gets mis-parsed
  as a DAG).

It does NOT execute tasks — a full ``dag.test()`` run needs the live Qdrant /
LiteLLM / Docling / source-API services and belongs in an integration env.
"""

from __future__ import annotations

import importlib.util
import signal
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DAGS_SRC = ROOT / "src" / "data_ingestion" / "dags"
_SCRIPT = ROOT / "scripts" / "assemble_dags.py"

# Load assemble_dags.py (lives under scripts/, not on the package path).
_spec = importlib.util.spec_from_file_location("assemble_dags", _SCRIPT)
assert _spec and _spec.loader
assemble_dags = importlib.util.module_from_spec(_spec)
sys.modules["assemble_dags"] = assemble_dags
_spec.loader.exec_module(assemble_dags)


@pytest.fixture
def dag_volume(tmp_path: Path) -> Path:
    """Assemble all sources into one dags volume: <vol>/<source>/ per source."""
    vol = tmp_path / "dags"
    vol.mkdir()
    for source in assemble_dags.SOURCES:
        assemble_dags.assemble(source, DAGS_SRC, vol)
    return vol


def test_all_assembled_dags_discover_and_import(dag_volume: Path) -> None:
    pytest.importorskip("airflow")

    # The re-rooted packages import as ``<source>.*`` — the volume must be on
    # sys.path (Airflow's DagFileProcessor does this in production).
    sys.path.insert(0, str(dag_volume))
    try:
        # Airflow's per-file import watchdog uses Unix signals unavailable on
        # native Windows (prod runs on Linux); stub it there so the real import +
        # DAG-collection path still runs. No-op on Linux/macOS.
        import airflow.models.dagbag as dbmod

        if not hasattr(signal, "setitimer"):
            dbmod.timeout = lambda *a, **k: nullcontext()  # type: ignore[assignment]

        from airflow.models.dagbag import DagBag

        bag = DagBag(dag_folder=str(dag_volume), include_examples=False, safe_mode=True)
    finally:
        sys.path.remove(str(dag_volume))

    assert not bag.import_errors, (
        "assembled DAGs failed to import under the split-image layout:\n"
        + "\n".join(f"  {p}: {e}" for p, e in bag.import_errors.items())
    )

    # Every source must contribute at least one DAG.
    discovered_files = {Path(d.fileloc).name for d in bag.dags.values()}
    for source in assemble_dags.SOURCES:
        assert f"{source}_pipeline.py" in discovered_files, (
            f"no DAG discovered for source '{source}' "
            f"(discovered files: {sorted(discovered_files)})"
        )

    # .airflowignore must keep shared/ + modules/ support packages out of DAG
    # parsing: every discovered DAG comes from a loose *_pipeline.py file.
    non_pipeline = [
        d.fileloc for d in bag.dags.values()
        if not Path(d.fileloc).name.endswith("_pipeline.py")
    ]
    assert not non_pipeline, (
        f"support module(s) mis-parsed as DAGs (check .airflowignore): {non_pipeline}"
    )
