# hugo Community: running the stack locally

This directory contains everything needed to run hugo with Docker Compose on one machine. All commands in this guide run in `_docker/`.

## Structure

The stack is split into three Compose files that share the project name `hugo-community` and the Docker network `hugo-community_hugo-network`.

| File | Contents | Environment file |
| --- | --- | --- |
| `docker-compose.base.yml` | Open WebUI, LiteLLM, Keycloak, Langfuse with ClickHouse and an OpenTelemetry collector, Qdrant, Docling, Postgres, Redis, SeaweedFS as S3 object store, n8n, BookStack with MariaDB, Open Terminal. The local embedding and reranking models (Hugging Face Text Embeddings Inference) belong to the profile `local-models`. | `.env.base` |
| `docker-compose.data-ingestion.yml` | Apache Airflow with the DAGs `sharepoint_retrieval`, `bookstack_retrieval`, `markdown_to_qdrant` and `hello_world`. | `.env.data-ingestion` |
| `docker-compose.mcp.yml` | hugoMCP, the MCP server with the tool `search_knowledge`. | `.env.mcp` |

Further folders:

- `env-examples/`: templates for the three environment files.
- `config/`: configuration files mounted into the containers, among them `litellm-config.yaml` and `otel-collector-config.yaml`.
- `keycloak/realm-export.json/realm-export.json`: the realm `hugo` that Keycloak imports.
- `scripts/`: a test script that sends traces to the OpenTelemetry collector.

## Prerequisites

- Docker with Docker Compose v2.
- An API key for a model provider that LiteLLM supports. The example configuration is written for Azure OpenAI.
- For the data ingestion: the start check of Airflow expects Docker to have at least 4 GB of memory, 2 CPUs and 10 GB of free disk.

## Configuration

### 1. Environment file

Copy the template and edit the copy:

```bash
cp env-examples/.env.base.example .env.base
```

The file must be named `.env.base`, because the services also load it through `env_file`.

1. Replace every value that starts with `CHANGE_ME_` with a secret of your own, for example from `openssl rand -hex 32`. `LANGFUSE_ENCRYPTION_KEY` must be 64 hexadecimal characters, which is exactly what this command prints.
2. Replace every value that starts with `SET_TO_` with the value from the external service it names.
3. Variables marked with `# x` are required.
4. `BOOKSTACK_APP_KEY` has the format `base64:...`. Generate it with `docker run --rm --entrypoint /bin/bash lscr.io/linuxserver/bookstack:25.02.3 appkey`. In Git Bash on Windows write `//bin/bash`.
5. `S3_SECRET_ACCESS_KEY` and `LANGFUSE_S3_SECRET_ACCESS_KEY` must both be set. The service `seaweedfs-init` registers them in SeaweedFS and creates the buckets `openwebui-files` and `langfuse` on every start. Open WebUI and Langfuse wait until it has finished.

`COMPANY_NAME` is the prefix of all container names and defaults to `local`, which gives names such as `local-openwebui` and `local-litellm`. The templates for data ingestion and hugoMCP contain host names with this prefix (`local-litellm`, `local-openwebui-qdrant`). If you change `COMPANY_NAME`, change it in all three environment files and adjust these host names.

### 2. Model provider

Enter the credentials of your provider in `.env.base`:

- Azure OpenAI chat models: `AZURE_API_BASE`, `AZURE_API_KEY`
- Azure OpenAI embedding model: `AZURE_EMBEDDING_API_BASE`, `AZURE_EMBEDDING_API_KEY`
- A second Azure resource: `AZURE_ADDITIONAL_MODEL_API_BASE`, `AZURE_ADDITIONAL_MODEL_API_KEY`
- Google Gemini: `GOOGLE_GENAI_API_KEY`, `GOOGLE_GENAI_API_BASE`

These variables only take effect when `config/litellm-config.yaml` refers to them, see the next step.

### 3. LiteLLM model configuration

`config/litellm-config.yaml` defines which models Open WebUI, the data ingestion and hugoMCP can use. It has two parts.

`credential_list` names sets of credentials and reads their values from the environment:

```yaml
credential_list:
    - credential_name: llm_credentials
      credential_values:
          api_key: "os.environ/AZURE_API_KEY"
          api_base: "os.environ/AZURE_API_BASE"
    - credential_name: embedding_credentials
      credential_values:
          api_key: "os.environ/AZURE_EMBEDDING_API_KEY"
          api_base: "os.environ/AZURE_EMBEDDING_API_BASE"
```

`model_list` defines the models. Each one refers to a credential set:

```yaml
model_list:
    - model_name: text-embedding-3-large
      litellm_params:
          model: azure/text-embedding-3-large
          litellm_credential_name: embedding_credentials
      model_info:
          mode: embedding
    - model_name: gpt-4.1
      litellm_params:
          model: azure/gpt-4.1
          litellm_credential_name: llm_credentials
```

The shipped file defines `text-embedding-3-large`, `gpt-4.1` and `gpt-5.4` on Azure OpenAI. Adjust the list to the deployments you have. For another provider change the prefix of `model`, for example `openai/model-name` or `gemini/model-name`, and add a matching credential set. The [LiteLLM documentation](https://docs.litellm.ai/docs/providers) lists all providers.

Notes:

- Every model in this file is visible to all Open WebUI users. Restrict access in Open WebUI, see the [Open WebUI documentation on access control](https://docs.openwebui.com/features/rbac/).
- `RAG_EMBEDDING_MODEL` in `.env.base` and `EMBEDDING_MODEL` in `.env.data-ingestion` and `.env.mcp` must name an embedding model from this file. The templates use `text-embedding-3-large`.
- `DOCLING_VLM_MODEL` in `.env.base` and `.env.data-ingestion` must name a vision-capable chat model from this file. The templates use `gpt-4.1`.
- Models can also be added in the LiteLLM interface at `http://localhost:4000/ui`.

### 4. Documents, embedding and retrieval

The settings for uploaded documents are in `.env.base`:

- `RAG_EMBEDDING_ENGINE=openai` and `RAG_EMBEDDING_MODEL` send embedding requests to LiteLLM (`RAG_OPENAI_API_BASE_URL`).
- `CHUNK_SIZE`, `CHUNK_OVERLAP` and `CHUNK_MIN_SIZE_TARGET` control chunking, `RAG_TOP_K`, `RAG_TOP_K_RERANKER` and `RAG_RELEVANCE_THRESHOLD` control retrieval. A changed chunk configuration applies to documents uploaded afterwards. Existing knowledge bases have to be indexed again.
- `DOCLING_PARAMS` holds the conversion options for Docling as JSON. The value in the template selects the VLM pipeline: Docling sends every page as an image to the model `DOCLING_VLM_MODEL` through LiteLLM. Remove the value to use the standard Docling pipeline. The [docling-serve documentation](https://github.com/docling-project/docling-serve/blob/0ec67a37b76d2536f6b56586acce5322d778a538/docs/usage.md) lists all options.

### 5. Keycloak realm

Keycloak imports the realm `hugo` from `keycloak/realm-export.json/realm-export.json`. The file contains placeholders that you replace before the first start:

| Entry in the realm file | Placeholder | Must match |
| --- | --- | --- |
| Client `openwebui`, `secret` | `CHANGE_ME_keycloak_oauth_client_secret` | `OAUTH_CLIENT_SECRET` in `.env.base` |
| Client `bookstack`, `secret` | `CHANGE_ME_bookstack_oidc_client_secret` | `BOOKSTACK_OIDC_CLIENT_SECRET`, see the [BookStack setup guide](../_docu/developer/bookstack/setup-guide.md) |
| Client `hugo-mcp-backend`, `secret` | `CHANGE_ME_backend_client_secret` | the client secret an MCP client uses, see the [hugoMCP reference](../_docu/developer/mcp/mcp.md) |
| Users `admin`, `user1` to `user5`, `dev` | `change_me_securely` | the passwords you sign in with |

The user `admin` is a member of the Keycloak group `Admin`. Open WebUI reads the `groups` claim and gives members of this group the admin role (`OAUTH_ADMIN_ROLES`). The user `dev` is disabled.

Keycloak runs in development mode and keeps its data inside the container. It imports the realm file when the container is created. After `docker compose down` the next start imports the file again, and changes made in the admin console are gone.

Add this line to your hosts file (`C:\Windows\System32\drivers\etc\hosts` on Windows, `/etc/hosts` on macOS and Linux), so your browser and the containers reach Keycloak under the same name:

```
127.0.0.1 keycloak
```

## Starting the stack

### Base stack

```bash
docker compose --env-file .env.base -f docker-compose.base.yml up -d
```

Open `http://localhost:3000` and sign in with a user of the realm `hugo`. The Keycloak admin console at `http://localhost:7080/admin` uses `KEYCLOAK_ADMIN` and `KEYCLOAK_ADMIN_PASSWORD` from `.env.base`.

### Local embedding and reranking models

The services `hf-embedding-inference` and `hf-reranking-inference` start only with the profile `local-models`:

```bash
docker compose --env-file .env.base -f docker-compose.base.yml --profile local-models up -d
```

`HF_EMBEDDING_MODEL` and `HF_RERANKING_MODEL` select the models (`Qwen/Qwen3-Embedding-0.6B` and `BAAI/bge-reranker-v2-m3`). The template pins the CPU images with `HF_TEI_EMBEDDING_IMAGE_VERSION=cpu-1.8` and `HF_TEI_RERANKING_IMAGE_VERSION=cpu-1.8`. The embedding model alone takes more than 20 GB of memory on a CPU. The models are downloaded to `models/` on the first start.

To use the local embedding model, define it in the LiteLLM configuration and set `RAG_EMBEDDING_MODEL` to its name. `config/litellm-config-hf-embedding.yaml` is a starting point for such a configuration.

### Langfuse keys

Langfuse issues its API keys in its own interface, so this step follows the first start.

1. Open `http://localhost:3001` and create an account, an organization and a project.
2. Create API keys in the project settings and copy the public key (`pk-lf-...`) and the secret key (`sk-lf-...`).
3. Enter them in `.env.base`:

   ```bash
   LANGFUSE_PUBLIC_KEY=pk-lf-your-public-key
   LANGFUSE_SECRET_KEY=sk-lf-your-secret-key
   ```

4. The OpenTelemetry collector authenticates with the Base64 form of `public key:secret key`. Generate it and enter it as `LANGFUSE_OTEL_AUTH_HEADER`:

   ```bash
   echo -n "pk-lf-your-public-key:sk-lf-your-secret-key" | base64
   ```

   ```powershell
   [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("pk-lf-your-public-key:sk-lf-your-secret-key"))
   ```

5. Start the base stack again with the command above. Compose recreates the containers whose configuration changed.
6. Set `LANGFUSE_AUTH_DISABLE_SIGNUP=true` once your account exists, so nobody else can register.

To check the path through the collector, send test traces from the host. The script needs Python:

```bash
pip install -r scripts/requirements-otel-test.txt
python scripts/test_otel_trace.py
```

It sends three traces of the service `hugo-otel-test` to `http://localhost:4318`. They appear in Langfuse under **Tracing**.

LiteLLM reports model calls through the callbacks in `config/litellm-config.yaml`:

```yaml
litellm_settings:
    drop_params: True
    success_callback: ["langfuse"]
    failure_callback: ["langfuse"]
```

Remove the two callback lines to run LiteLLM without reporting to Langfuse. The [instrumentation guide](../_docu/developer/observability/instrumentation_guide.md) describes how further services send traces.

### Data ingestion

```bash
cp env-examples/.env.data-ingestion.example .env.data-ingestion
```

Set `LITELLM_MASTER_KEY` and `QDRANT_API_KEY` in `.env.data-ingestion` to the values from `.env.base` and fill in the variables of the source you want to ingest. Then start Airflow:

```bash
docker compose --env-file .env.data-ingestion -f docker-compose.data-ingestion.yml up -d --build
```

`--build` builds the image `hugo-data-ingestion:latest` from `../data-ingestion/Dockerfile`. The DAG files are mounted from `../data-ingestion/src/data_ingestion/dags`.

The base stack must be running, because the pipelines call LiteLLM, Docling and Qdrant and read from BookStack. Airflow is available at `http://localhost:8088`. All pipelines write to the Qdrant collection `QDRANT_COLLECTION` (default `hugo-knowledge`).

Details: [Airflow](../_docu/developer/data-ingestion/airflow.md), [SharePoint setup](../_docu/user/installation/sharepoint.md), [BookStack setup](../_docu/developer/bookstack/setup-guide.md).

### hugoMCP

```bash
cp env-examples/.env.mcp.example .env.mcp
```

Set these values in `.env.mcp`:

- `MCP_API_KEY`: the key clients send, for example from `openssl rand -hex 32`
- `LITELLM_API_KEY`: the value of `LITELLM_MASTER_KEY` from `.env.base`
- `QDRANT_API_KEY`: the value from `.env.base`
- `QDRANT_COLLECTION_NAME`: the collection the data ingestion writes to (`hugo-knowledge` by default)
- `MCP_PUBLIC_URL`: the URL clients use, `http://localhost:8090` on a local machine. Compose refuses to start without it.

Then start the server:

```bash
docker compose --env-file .env.mcp -f docker-compose.mcp.yml up -d --build
```

The base stack must be running, because hugoMCP joins its network. Open WebUI reaches the server at `http://local-hugo-mcp:8090/mcp`, clients on the host at `http://localhost:8090/mcp`. Connecting clients is described in the [hugoMCP overview](../_docu/project/mcp-integration.md) and the [hugoMCP reference](../_docu/developer/mcp/mcp.md).

### Notes on Compose

- All three files belong to the project `hugo-community`. When you start one of them, Compose lists the containers of the other files as orphans. This message is expected. Do not add `--remove-orphans`.
- Always pass `--env-file`, also for `down`, `ps` and `logs`. Without it Compose stops because required variables are missing.
- To stop everything, stop hugoMCP and the data ingestion first, then the base stack:

  ```bash
  docker compose --env-file .env.mcp -f docker-compose.mcp.yml down
  docker compose --env-file .env.data-ingestion -f docker-compose.data-ingestion.yml down
  docker compose --env-file .env.base -f docker-compose.base.yml down
  ```

  The volumes with your data stay. `down -v` deletes them.

## Service endpoints

| Service | Address | Compose file |
| --- | --- | --- |
| Open WebUI | `http://localhost:3000` | base |
| LiteLLM API and Swagger UI | `http://localhost:4000` | base |
| LiteLLM admin interface | `http://localhost:4000/ui` | base |
| Keycloak | `http://localhost:7080`, admin console at `/admin` | base |
| Langfuse | `http://localhost:3001` | base |
| OpenTelemetry collector | `localhost:4317` (gRPC), `http://localhost:4318` (HTTP), health at `http://localhost:13133/health` | base |
| Qdrant | `http://localhost:6333`, dashboard at `/dashboard` | base |
| Docling | `http://localhost:5001`, web interface at `/ui` when `DOCLING_SERVE_ENABLE_UI=true` | base |
| SeaweedFS S3 API | `http://localhost:8333` | base |
| n8n | `http://localhost:5678` | base |
| BookStack | `http://localhost:6875` | base |
| Open Terminal | `http://localhost:8002` | base |
| Postgres of Open WebUI | `localhost:5433` | base |
| Redis of Open WebUI | `localhost:6379` | base |
| MariaDB of BookStack | `localhost:3306` | base |
| Embedding model (TEI) | `http://localhost:8083` | base, profile `local-models` |
| Reranking model (TEI) | `http://localhost:8082` | base, profile `local-models` |
| Airflow | `http://localhost:8088` | data ingestion |
| Postgres of Airflow | `localhost:5432` | data ingestion |
| hugoMCP | `http://localhost:8090/mcp`, health at `http://localhost:8090/health` | mcp |

## Troubleshooting

- **Port conflicts**: the stack publishes the host ports 3000, 3001, 3306, 4000, 4317, 4318, 5001, 5432, 5433, 5678, 6333, 6379, 6875, 7080, 7443, 8002, 8088, 8090, 8333 and 13133, with the profile `local-models` also 8082 and 8083.
- **Compose stops with "KEYCLOAK_ADMIN_PASSWORD must be set"**: the command ran without `--env-file .env.base`, or the variable is empty.
- **Open WebUI and Langfuse do not start**: check `docker logs local-openwebui-seaweedfs-init`. The container ends with an error when one of the two S3 secrets is missing or SeaweedFS is not reachable.
- **Sign-in redirects to a page that cannot be reached**: the hosts entry `127.0.0.1 keycloak` is missing.
- **Sign-in fails with an invalid client secret**: `OAUTH_CLIENT_SECRET` in `.env.base` differs from the secret of the client `openwebui` in the realm file.
- **Embedding errors on upload**: `RAG_EMBEDDING_MODEL` names a model that is missing in `config/litellm-config.yaml`.
- **Document conversion fails**: with the VLM pipeline from the template, `DOCLING_VLM_MODEL` must be a model LiteLLM can reach. Check `docker logs local-docling`.
- **hugoMCP does not start**: `MCP_PUBLIC_URL` is missing in `.env.mcp`, or the base stack and its network are not up.

## Images

Image versions are pinned to the state of July 2026. Tags with a variable are set in the environment file of the Compose file, the other tags are fixed in the Compose file.

| Service | Compose file | Image | Tag variable | Default tag |
| --- | --- | --- | --- | --- |
| Open WebUI | base | `ghcr.io/open-webui/open-webui` | `OPENWEBUI_IMAGE_TAG` | `v0.9.6` |
| LiteLLM | base | `ghcr.io/berriai/litellm` | `LITELLM_IMAGE_TAG` | `v1.81.3-stable` |
| Postgres of LiteLLM | base | `postgres` | fixed | `17` |
| Keycloak | base | `quay.io/keycloak/keycloak` | fixed | `24.0` |
| Langfuse | base | `langfuse/langfuse` | `LANGFUSE_IMAGE_TAG` | `3` |
| Langfuse worker | base | `langfuse/langfuse-worker` | `LANGFUSE_IMAGE_TAG` | `3` |
| Postgres of Langfuse | base | `postgres` | fixed | `17-alpine` |
| ClickHouse | base | `clickhouse/clickhouse-server` | `LANGFUSE_CLICKHOUSE_IMAGE_TAG` | `24` |
| Redis of Langfuse | base | `redis` | fixed | `7-alpine` |
| OpenTelemetry collector | base | `otel/opentelemetry-collector-contrib` | `OTEL_COLLECTOR_IMAGE_TAG` | `0.96.0` |
| Qdrant | base | `qdrant/qdrant` | `QDRANT_IMAGE_TAG` | `v1.14.1` |
| Docling | base | `ghcr.io/docling-project/docling-serve` | `DOCLING_IMAGE_TAG` | `v1.21.0` |
| Embedding model (TEI) | base | `ghcr.io/huggingface/text-embeddings-inference` | `HF_TEI_EMBEDDING_IMAGE_VERSION` | `1.8`, template `cpu-1.8` |
| Reranking model (TEI) | base | `ghcr.io/huggingface/text-embeddings-inference` | `HF_TEI_RERANKING_IMAGE_VERSION` | `1.8`, template `cpu-1.8` |
| Postgres of Open WebUI | base | `postgres` | fixed | `17-alpine` |
| Redis of Open WebUI | base | `redis` | fixed | `8.2-alpine` |
| SeaweedFS and `seaweedfs-init` | base | `chrislusf/seaweedfs` | fixed | `4.48` |
| n8n | base | `n8nio/n8n` | `N8N_IMAGE_TAG` | `1.122.4` |
| BookStack | base | `lscr.io/linuxserver/bookstack` | `BOOKSTACK_IMAGE_TAG` | `25.02.3` |
| MariaDB of BookStack | base | `mariadb` | `BOOKSTACK_DB_IMAGE_TAG` | `11` |
| Open Terminal | base | `ghcr.io/open-webui/open-terminal` | `OPEN_TERMINAL_IMAGE_TAG` | `0.11.34` |
| Airflow | data ingestion | `hugo-data-ingestion`, built from `../data-ingestion/Dockerfile` on `apache/airflow:3.1.7-python3.13` | fixed | `latest` |
| Postgres of Airflow | data ingestion | `postgres` | fixed | `17-alpine` |
| hugoMCP | mcp | `hugo-mcp`, built from `../mcp/hugo-mcp/Dockerfile` | `MCP_IMAGE_TAG` | `0.1.0` |

Notes on versions:

- Open WebUI needs `v0.9.6` or newer for MCP tool server connections.
- Docling needs `v1.21.0` or newer for the VLM pipeline through a remote model.
