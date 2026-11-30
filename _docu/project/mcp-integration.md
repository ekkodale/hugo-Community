# hugoMCP overview

hugoMCP is a [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server. It offers the knowledge base of hugo as the tool `search_knowledge` to Open WebUI and to any other MCP client, for example Claude Code, OpenCode or Cursor. The model decides when to call the tool. The server runs the search and returns the matching text passages with their sources.

The server lives in `mcp/hugo-mcp`. This page shows how it fits into the stack and how to start it. The [hugoMCP reference](../developer/mcp/mcp.md) lists all environment variables, the authentication modes and the configuration of each client.

## How it fits into the stack

```
Sources (SharePoint, BookStack, Markdown files)
        │  data ingestion (Airflow)
        ▼
Qdrant collection          LiteLLM (embedding model)
        ▲                         ▲
        └──── search_knowledge ───┘
                    ▲
                    │
                 hugoMCP
                    │  MCP (Streamable HTTP)
                    ├──▶ Open WebUI
                    └──▶ Claude Code, OpenCode, Cursor, other MCP clients
```

For a question, `search_knowledge` asks LiteLLM for the embedding of the query and searches the Qdrant collection named in `QDRANT_COLLECTION_NAME`. The data ingestion writes to the collection named in `QDRANT_COLLECTION` (default `hugo-knowledge`), so both variables must name the same collection. `EMBEDDING_MODEL` must be the model the data ingestion used.

## Starting hugoMCP

hugoMCP is its own Compose file. It joins the network of the base stack, so start the base stack first.

```bash
cd _docker
cp env-examples/.env.mcp.example .env.mcp
docker compose --env-file .env.mcp -f docker-compose.mcp.yml up -d --build
```

Before the start, set `MCP_API_KEY`, `MCP_PUBLIC_URL`, `LITELLM_API_KEY`, `QDRANT_API_KEY` and `QDRANT_COLLECTION_NAME` in `.env.mcp`. The [start guide](../../_docker/README.md#hugomcp) explains each value.

The server answers at `http://localhost:8090/mcp`, its health check at `http://localhost:8090/health`.

To run the server without Docker:

```bash
cd mcp/hugo-mcp
uv sync
cp .env.example .env          # then fill in MCP_API_KEY, QDRANT_* and LITELLM_*
uv run python src/server.py   # HTTP on port 8090
```

## Connecting Open WebUI

In the Open WebUI Admin Panel open **Settings → Tools → Manage Tool Servers**, click **+** and set:

- **Type:** `MCP Streamable HTTP`
- **URL:** `http://local-hugo-mcp:8090/mcp`. Open WebUI runs in a container, so it needs the container name of hugoMCP. `localhost` would point to Open WebUI itself.
- **Auth:** `Bearer` with your `MCP_API_KEY` when the server runs with `MCP_AUTH_MODE=apikey`. With `MCP_AUTH_MODE=keycloak` Open WebUI forwards the Keycloak token of the signed-in user, see [token forwarding](../developer/mcp/mcp.md#open-webui-token-forwarding).

After saving, the tool is available to all models. A model receives the tool description once its **Function Calling** setting is `Native` (**Admin Panel → Settings → Models → model → Advanced Parameters**).

The reference has a [troubleshooting section](../developer/mcp/mcp.md#troubleshooting) for connection problems.
