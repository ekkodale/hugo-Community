# hugo Community

> An AI assistant for your company's knowledge that runs on your own infrastructure. Version 2026.07.

[![Open WebUI](https://img.shields.io/badge/Powered%20by-Open%20WebUI-blue?style=for-the-badge)](https://openwebui.com/)
[![LiteLLM](https://img.shields.io/badge/AI%20Gateway-LiteLLM-green?style=for-the-badge)](https://litellm.ai/)
[![Docker](https://img.shields.io/badge/Runs%20on-Docker-2496ED?style=for-the-badge&logo=docker)](https://docker.com/)

hugo brings a chat interface and your documents together. It reads your sources (SharePoint, BookStack, Markdown files), turns them into a searchable knowledge base and answers questions with references to the original documents. Everything runs in containers you operate, and the language model is reached through a gateway you configure, so you decide which provider sees which data.

## What is inside

| Feature | What it does |
|---|---|
| Chat | Open WebUI with Postgres, Redis and SeaweedFS as S3 file storage, plus Open Terminal |
| Knowledge search over MCP | hugoMCP offers `search_knowledge` to Open WebUI and to any other MCP client, protected by an API key or Keycloak |
| Data ingestion | Airflow pipelines for SharePoint, BookStack and local Markdown files: Docling converts documents, chunks are embedded and stored in Qdrant |
| Document upload | Files dropped into the chat are converted by Docling |
| Sign-in | Keycloak with a ready realm for Open WebUI, BookStack and hugoMCP |
| Model gateway | LiteLLM in front of Azure OpenAI, Google Gemini or any other provider LiteLLM supports |
| Observability | Langfuse with an OpenTelemetry collector traces every model call |
| Wiki | BookStack as a ready knowledge source |
| Workflows | n8n for automations around the assistant |
| Local models | Hugging Face Text Embeddings Inference for embedding and reranking on your own hardware |

## Quick start

You need Docker with Docker Compose v2 and an API key for a model provider. All commands run in `_docker/`. Image versions are pinned to the state of July 2026.

1. Copy the example configuration. Replace every `CHANGE_ME_` and `SET_TO_` value and enter your model provider in `.env.base` and `config/litellm-config.yaml`.

   ```bash
   cd _docker
   cp env-examples/.env.base.example .env.base
   ```

2. Set the passwords and client secrets in `keycloak/realm-export.json/realm-export.json`. Keycloak imports this realm on its first start.

3. Add `127.0.0.1 keycloak` to your hosts file, so your browser and the containers reach Keycloak under the same name.

4. Start the base stack.

   ```bash
   docker compose --env-file .env.base -f docker-compose.base.yml up -d
   ```

5. Open http://localhost:3000 and sign in with a user of the `hugo` realm.

Langfuse issues its API keys in its own interface at http://localhost:3001. Enter them as `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_OTEL_AUTH_HEADER` in `.env.base` and start the base stack again.

The local embedding and reranking models start on request. They need a GPU or plenty of memory: the embedding model alone takes more than 20 GB on a CPU.

```bash
docker compose --env-file .env.base -f docker-compose.base.yml --profile local-models up -d
```

### Data ingestion

```bash
cp env-examples/.env.data-ingestion.example .env.data-ingestion
docker compose --env-file .env.data-ingestion -f docker-compose.data-ingestion.yml up -d --build
```

Fill in the variables of the source you want to ingest. The pipelines appear in Airflow at http://localhost:8088.

### hugoMCP

```bash
cp env-examples/.env.mcp.example .env.mcp
docker compose --env-file .env.mcp -f docker-compose.mcp.yml up -d --build
```

Set `QDRANT_COLLECTION_NAME` in `.env.mcp` to the collection the data ingestion writes to. Then connect Open WebUI in the Admin Panel under **Settings → Tools → Manage Tool Servers**: type `MCP Streamable HTTP`, URL `http://local-hugo-mcp:8090/mcp`, auth `Bearer` with your `MCP_API_KEY`. Models call the tool once their **Function Calling** setting is `Native`.

### Services

| Service | Address |
|---|---|
| Open WebUI | http://localhost:3000 |
| LiteLLM | http://localhost:4000 |
| Keycloak | http://localhost:7080 |
| Langfuse | http://localhost:3001 |
| BookStack | http://localhost:6875 |
| n8n | http://localhost:5678 |
| Airflow | http://localhost:8088 |
| hugoMCP | http://localhost:8090/mcp |

## Documentation

The [start guide](./_docker/README.md) covers configuration, start and troubleshooting in detail. The [documentation index](./_docu/README.md) lists the user guide and the admin guide in English and German, the setup of SharePoint and BookStack as sources, the hugoMCP reference and the Langfuse instrumentation guide.

## License

hugo Community is licensed under the Apache License 2.0, see [LICENSE](./LICENSE) and [NOTICE](./NOTICE). The stack pulls third-party images and libraries under their own licenses, listed in [the license overview](./_docu/licenses/license_overview.md) with their license texts next to it.

## Contact

Questions, feedback or interest in hugo for your organization: [contact@ekkodale.com](mailto:contact@ekkodale.com)

---

<div align="center">

**🔒 Your Data. Your AI. Your Competitive Advantage.**

_Built with ❤️ for enterprises that value data sovereignty and AI innovation_

</div>
