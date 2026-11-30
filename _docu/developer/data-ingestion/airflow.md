# Apache Airflow

The data ingestion of hugo runs as Airflow pipelines (DAGs). They read documents from a source, convert them with Docling, split them into chunks, create embeddings through LiteLLM and store them in Qdrant.

## Starting Airflow

Airflow has its own Compose file. The base stack must be running, because the pipelines call LiteLLM, Docling and Qdrant.

```bash
cd _docker
cp env-examples/.env.data-ingestion.example .env.data-ingestion
docker compose --env-file .env.data-ingestion -f docker-compose.data-ingestion.yml up -d --build
```

`--build` builds the image `hugo-data-ingestion:latest` from `data-ingestion/Dockerfile`: Apache Airflow 3.1.7 with the Python packages from `data-ingestion/requirements-dags.txt`. The Compose file starts these containers:

| Container | Task |
| --- | --- |
| `local-airflow-db` | Postgres with the Airflow metadata |
| `local-airflow-init` | Runs once, migrates the database and prepares the folders |
| `local-airflow-apiserver` | Web interface and API, published on port 8088 |
| `local-airflow-scheduler` | Schedules the DAG runs and executes the tasks (`LocalExecutor`, one task at a time) |
| `local-airflow-dag-processor` | Reads the DAG files |
| `local-airflow-triggerer` | Runs deferrable operators |

## DAGs

| DAG | Schedule | Purpose |
| --- | --- | --- |
| `sharepoint_retrieval` | `30 2 * * *` (02:30 UTC) | Ingests the files of a SharePoint document library, see [SharePoint data retrieval](sharepoint-data-retrieval.md) |
| `bookstack_retrieval` | `0 1 * * *` (01:00 UTC) | Ingests the pages of BookStack, see [BookStack data retrieval](bookstack-data-retrieval.md) |
| `markdown_to_qdrant` | manual | Ingests the Markdown files of a directory |
| `hello_world` | manual | Prints a line, a test that Airflow runs tasks |

The DAG files are in `data-ingestion/src/data_ingestion/dags` and are mounted into the containers as `/opt/airflow/dags`. Airflow picks up a changed or new file within about five seconds (`AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL`). The folders `modules/` and `shared/` hold the code the DAG files import, `.airflowignore` keeps the DAG processor from scanning them. A new Python package for a DAG goes into `requirements-dags.txt`, followed by a start with `--build`.

New DAGs are active right away (`AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=false`). The two scheduled DAGs fail until the variables of their source are set in `.env.data-ingestion`. Pause a DAG you do not use with the toggle in the Airflow UI.

Task logs are written to `data-ingestion/src/data_ingestion/logs`.

### Shared processing

Every ingestion DAG hands its documents to the task group `processor` (`dags/shared/tasks/processor.py`):

1. `delete_documents_task` removes the Qdrant points of documents that were deleted in the source or are about to be stored again.
2. `chunk_embed_store_task` sends each document to Docling (`DOCLING_SERVER_URL`), splits the result into chunks of at most 512 tokens, requests the embeddings from LiteLLM (`EMBEDDING_MODEL`) and writes the points to Qdrant.

All DAGs write to the collection named in `QDRANT_COLLECTION` (default `hugo-knowledge`). The collection is created on the first run.

### `markdown_to_qdrant`

The DAG reads all `*.md` files below one directory in the Airflow containers. The directory comes from the Airflow Variable `markdown_source_path` (default `/opt/airflow/data/markdown`). The Airflow Variable `ingestion_source` sets the source that is stored with each document (default `unknown`). Set both under **Admin → Variables** in the Airflow UI.

## Configuration

The variables are in `_docker/.env.data-ingestion`.

| Variable | Purpose |
| --- | --- |
| `LITELLM_HOST`, `LITELLM_PORT`, `LITELLM_MASTER_KEY` | LiteLLM of the base stack. The key must equal `LITELLM_MASTER_KEY` in `.env.base`. |
| `LITELLM_TIMEOUT` | Timeout of an embedding request in seconds (default `120`) |
| `EMBEDDING_MODEL` | Embedding model, must be defined in `_docker/config/litellm-config.yaml` |
| `QDRANT_HOST`, `QDRANT_PORT`, `QDRANT_API_KEY` | Qdrant of the base stack. The key must equal `QDRANT_API_KEY` in `.env.base`. |
| `QDRANT_COLLECTION` | Collection all DAGs write to (default `hugo-knowledge`) |
| `QDRANT_TIMEOUT`, `QDRANT_BATCH_SIZE` | Timeout of the Qdrant client in seconds (default `300`) and points per upsert call (default `100`) |
| `DOCLING_SERVER_URL`, `DOCLING_API_KEY` | Docling of the base stack |
| `DOCLING_PARAMS`, `DOCLING_VLM_MODEL` | Conversion options for Docling as JSON. The value in the template selects the VLM pipeline with the model `DOCLING_VLM_MODEL`. Remove the value of `DOCLING_PARAMS` to use the standard Docling pipeline. A value that is not valid JSON fails the task. |
| `DOCLING_TIMEOUT` | Time Docling gets per document in seconds (default `300`). A document that takes longer is skipped. |
| `DOCLING_FAILURE_RECOVERY_WAIT` | Pause in seconds after a failed conversion before the next document is sent (default `30`) |
| `AIRFLOW_WEBSERVER_PORT` | Host port of the Airflow UI (default `8088`) |
| `AIRFLOW__CORE__ALLOWED_DESERIALIZATION_CLASSES` | Classes the tasks may pass to each other. The template lists the data models of the DAGs. Without it tasks cannot exchange these objects. |
| `BOOKSTACK_*` | See [BookStack data retrieval](bookstack-data-retrieval.md) |
| `SHAREPOINT_*` | See [SharePoint data retrieval](sharepoint-data-retrieval.md) |

## Airflow UI

The Airflow UI at `http://localhost:8088` provides a web-based interface to monitor, manage, and visualize your DAGs. You can view the status of DAG runs and individual tasks using the graph view or state matrix. The UI also allows you to inspect logs, task details, and execution history for each DAG.

Sign in as `admin`. Airflow generates the password on the first start and writes it to the log of the API server (`docker logs local-airflow-apiserver`).

For more details, see the official documentation: https://airflow.apache.org/docs/apache-airflow/stable/ui.html

### Triggering DAGs

To trigger a DAG for the first time, ensure the DAG is unpaused (use the toggle in the UI). Do not manually trigger the DAG if the `start_date` is set in the past, as this will result in two runs being created instead of one. When manually triggering a DAG, you can provide extended configuration as JSON (e.g., to set `last_updated_after` for incremental syncs):

```
{"last_updated_after": "2026-02-20T10:00:00+00:00"}
```

This allows you to control the execution context for DAGs that depend on specific dates or parameters.

## Define Date of Last Execution

The DAGs `sharepoint_retrieval` and `bookstack_retrieval` use the date of the last successful execution to perform incremental syncs (task `get_last_updated_after`). This is determined using the following priority:

1. **Manual Runs**: Override via DAG trigger configuration in the Airflow UI:
   - Navigate to DAGs → Select DAG → Trigger DAG w/ config
   - Add parameter: `{"last_updated_after": "2026-02-20T10:00:00+00:00"}`
   - The `params.last_updated_after` value takes precedence over all other sources.

2. **Scheduled Runs**: Use `context.get("prev_start_date_success")` to get the start time of the previous successful DAG run. This automatically enables incremental syncs for scheduled executions.

3. **First Run**: If no previous execution exists and no manual override is provided, the DAG processes all available data.

## Airflow 3 architecture

The stack runs Airflow 3. Its architecture explains the containers listed above and what DAG code may do.

- The API server is currently the sole access point for the metadata DB for tasks and workers.
- It supports several applications: the Airflow REST API, an internal API for the Airflow UI that hosts static JS, and an API for workers to interact with when executing TIs via the task execution interface.
- Workers communicate with the API server instead of directly with the database.
- Dag processor and Triggerer utilize the task execution mechanism for their tasks, especially when they require variables or connections.

**Database Access Restrictions**
- In Airflow 3, direct metadata database access from task code is now restricted. This is a key security and architectural improvement that affects how Dag authors interact with Airflow resources:
  - **No Direct Database Access:** Task code can no longer directly import and use Airflow database sessions or models.
  - **API-Based Resource Access:** All runtime interactions (state transitions, heartbeats, XComs, and resource fetching) are handled through a dedicated Task Execution API.
  - **Enhanced Security:** This ensures isolation and security by preventing malicious task code from accessing or modifying the Airflow metadata database.
  - **Stable Interface:** The Task SDK provides a stable, forward-compatible interface for accessing Airflow resources without direct database dependencies.

All Airflow containers need the same value of `AIRFLOW__API_AUTH__JWT_SECRET`, otherwise no DAG runs. The Compose file sets it for every container.

## References

- [Running Airflow in Docker](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html)
- [Best Practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html#testing-a-dag)
- [DAGs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html)
- [Local Executor](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/executor/local.html)
