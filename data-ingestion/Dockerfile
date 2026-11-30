# HUGO Data Ingestion - Airflow BASE image (no DAGs)
#
# Stable image: Apache Airflow + pinned Python dependencies + the pre-downloaded
# tiktoken encoding used by the HybridChunker. It deliberately contains NO DAG
# files and is built only from public sources, so it changes rarely.
#
# DAG files are delivered separately by the tiny per-source `dags-<source>`
# images (see Dockerfile.dags). At stack startup their loader containers copy the
# DAGs into the shared /opt/airflow/dags volume, so a DAG change never triggers a
# rebuild of this base image.
#
# Build: docker build -t hugo-data-ingestion:latest .

ARG AIRFLOW_IMAGE_TAG=3.1.7-python3.13
FROM apache/airflow:${AIRFLOW_IMAGE_TAG}

# Install Python packages needed by the DAGs at runtime. The deployed runtime
# set is curated in requirements-dags.txt; a CI guard keeps it in sync with the DAG imports.
USER airflow
COPY requirements-dags.txt /tmp/requirements-dags.txt
# Install the runtime deps, then pre-download the tiktoken encoding used by the
# HybridChunker (single layer).
RUN pip install --no-cache-dir -r /tmp/requirements-dags.txt \
    && python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"
