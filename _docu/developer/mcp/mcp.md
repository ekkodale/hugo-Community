# hugoMCP

hugoMCP is a configurable [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server that exposes knowledge base search (the tool `search_knowledge`) to any MCP-compatible AI client — including Claude Code, OpenCode, Cursor, OpenWebUI, and other MCP-compatible clients.

Connection details and the set of usable tools are controlled via environment variables — no code changes are required to control which tools a deployment exposes.

The server lives in `mcp/hugo-mcp`. Commands and file names on this page are relative to that directory unless a path says otherwise. The Compose setup is described in the [start guide](../../../_docker/README.md#hugomcp) and the [hugoMCP overview](../../project/mcp-integration.md).

## How It Works

```
Services (e.g. Qdrant vector DB, LiteLLM)
        ↑
   Tools  (e.g. Vector Search → search_knowledge)
        ↑
hugoMCP  ←─ configured via .env
        │
        │  MCP Protocol
        ├──────────────▶  Claude Code
        ├──────────────▶  OpenCode
        ├──────────────▶  Cursor
        ├──────────────▶  OpenWebUI
        └──────────────▶  … other MCP-compatible clients
```

The LLM client connects to the server once. From then on, the LLM decides autonomously when to call a tool — no special prompting required. The server handles each tool call — connecting to the underlying code and services — and feeds the results back to the LLM, which incorporates them into its answer.

---

## Quick Start

`search_knowledge` requires a reachable Qdrant and LiteLLM instance. Point the server at running instances (e.g. the base stack, whose Qdrant and LiteLLM are published on `localhost:6333` and `localhost:4000`) via `.env`.

```bash
# 1. Install dependencies
uv sync

# 2. Create your .env and fill in QDRANT_*, LITELLM_* and MCP_API_KEY
cp .env.example .env

# 3. Start the server (HTTP on port 8090)
uv run python src/server.py
```

---

## Prerequisites

- Python ≥ 3.11 (the Docker image ships Python 3.13)
- [uv](https://github.com/astral-sh/uv) (fast Python package manager)
- Docker (optional, for containerised deployment)

---

## Installation

```bash
uv sync
```

---

## Configuration

Create a `.env` file in `mcp/hugo-mcp`. Use `.env.example` as a starting point:

```bash
cp .env.example .env
# Edit .env with your settings
```

A pre-configured template is available in `samples/`:

| File | Description |
|---|---|
| `samples/.env.wiki` | Knowledge base search via Qdrant |

### All Environment Variables

#### Server

| Variable | Default | Description |
|---|---|---|
| `MCP_SERVER_NAME` | `hugo` | Display name shown in MCP clients |
| `MCP_TRANSPORT` | `streamable-http` | `streamable-http` for Docker/network, `stdio` for local subprocess |
| `MCP_SERVER_HOST` | `0.0.0.0` | Bind host (HTTP transport only) |
| `MCP_SERVER_PORT` | `8090` | Bind port (HTTP transport only) |

#### Authentication *(HTTP transport only — see [Authentication](#authentication))*

| Variable | Default | Description |
|---|---|---|
| `MCP_AUTH_MODE` | `apikey` | `apikey`, `keycloak`, or `both` (transition/development only) |
| `MCP_API_KEY` | — | Static API key (required for `apikey`/`both`). Never logged. |
| `MCP_PUBLIC_URL` | `http://localhost:8090` (bare run); **required** in compose | Public URL clients connect to, advertised verbatim in the RFC 9728 metadata. TLS required; plain `http://` only for localhost. The compose stack has no fallback and refuses to start until it is set — see the note below. |
| `MCP_CORS_ALLOW_ORIGINS` | _(empty)_ | Exact web origins allowed to make browser (cross-origin) requests, e.g. `["https://chat.example.com"]`. Empty (default) disables cross-origin browser access; server-side clients are unaffected. **Never `*`** — see [CORS](#cors-browser-based-clients). |
| `MCP_TRUST_PROXY_HEADERS` | `false` | Trust `X-Forwarded-For` for rate-limit client identity. Enable only behind a trusted proxy that overwrites the header. |
| `MCP_RATE_LIMIT_MAX_FAILURES` | `10` | Failed auth attempts within the window before a client IP is blocked (minimum `1`). |
| `MCP_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding window (seconds) over which failures are counted. |
| `MCP_RATE_LIMIT_BLOCK_SECONDS` | `300` | How long (seconds) a client IP stays blocked once the threshold is reached. |
| `MCP_REGISTER_RATE_LIMIT_MAX_REQUESTS` | `20` | DCR `/register` requests per client IP within the window before HTTP 429 (minimum `1`). Independent of the failed-auth limiter — see [DCR](#dynamic-client-registration-dcr). |
| `MCP_REGISTER_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding window (seconds) over which `/register` requests are counted. |
| `KEYCLOAK_URL` | — | Keycloak base URL (required for `keycloak`/`both`) |
| `KEYCLOAK_REALM` | — | Realm that issues tokens (required for `keycloak`/`both`) |
| `KEYCLOAK_CLIENT_ID` | — | Client ID of this server; used as the expected token audience |
| `KEYCLOAK_AUDIENCE` | `KEYCLOAK_CLIENT_ID` | Override the expected `aud` claim |
| `KEYCLOAK_ISSUER` | _(from discovery)_ | Expected `iss` claim. Set it when OIDC discovery is unreachable at startup or a proxy rewrites the issuer; a failed discovery without this value is a startup error. |
| `OIDC_DISCOVERY_TIMEOUT_SECONDS` | `5` | Timeout for the one-shot OIDC discovery request at startup; on timeout the server falls back to Keycloak's standard endpoint paths. |

#### Tools

| Variable | Default | Description |
|---|---|---|
| `MCP_TOOLS` | `[]` | JSON list of tools to enable, e.g. `["search_knowledge"]`. |
| `SEARCH_KNOWLEDGE_DESCRIPTION` | — (built-in) | Override the `search_knowledge` tool description — the text the LLM reads to decide how and when to call it. Blank/unset uses the built-in default. See [Tuning the `search_knowledge` description](#tuning-the-search_knowledge-description). |

#### LiteLLM *(required for `search_knowledge`)*

| Variable | Default | Description |
|---|---|---|
| `LITELLM_BASE_URL` | — | URL of your LiteLLM instance, e.g. `http://localhost:4000/v1` |
| `LITELLM_API_KEY` | — | LiteLLM API key |
| `EMBEDDING_MODEL` | `text-embedding-3-large` | Embedding model (must be configured in LiteLLM) |
| `LITELLM_TIMEOUT_SECONDS` | `30` | Timeout (seconds) for embedding requests to LiteLLM |

#### Qdrant *(required for `search_knowledge`)*

| Variable | Default | Description |
|---|---|---|
| `QDRANT_URL` | — | Qdrant URL, e.g. `http://localhost:6333` |
| `QDRANT_API_KEY` | — | Qdrant API key (leave empty if auth is disabled) |
| `QDRANT_COLLECTION_NAME` | — | Collection to search in |
| `QDRANT_RESULTS_LIMIT` | `10` | Maximum results returned per search (minimum `1`; an empty value falls back to `10`) |
| `QDRANT_SCORE_THRESHOLD` | — | Minimum similarity score (0–1). Omit to apply no score filter (results are still capped by `QDRANT_RESULTS_LIMIT`). |

---

## Available Tools

### `search_knowledge`

Searches the connected Qdrant vector database using semantic similarity. The LLM converts the user's question into a vector, finds the most similar document chunks, and uses them to formulate an answer with source references.

**Requires:** `QDRANT_URL`, `QDRANT_COLLECTION_NAME`, `LITELLM_BASE_URL`

#### Tuning the `search_knowledge` description

The tool description is the text the model reads *before* calling the tool — it is where you steer query formulation, multi-step recall, and the answer contract. A sensible default ships in [`src/tools/search_knowledge.py`](../../../mcp/hugo-mcp/src/tools/search_knowledge.py) (`_SEARCH_KNOWLEDGE_DOC`). To change it for a deployment without touching code, set `SEARCH_KNOWLEDGE_DESCRIPTION`. A blank or unset value falls back to the built-in default.

Because the value is usually multi-line, quote it accordingly:

- **`.env` file** — wrap the whole value in double quotes (literal newlines inside the quotes are kept):

  ```dotenv
  SEARCH_KNOWLEDGE_DESCRIPTION="Durchsucht die Wissensdatenbank …
  Nutze dieses Tool, wann immer …"
  ```

- **Docker Compose / `.env.mcp`** — prefer a YAML block scalar in an `environment:` mapping so the newlines survive:

  ```yaml
  environment:
    SEARCH_KNOWLEDGE_DESCRIPTION: |
      Durchsucht die Wissensdatenbank …
      Nutze dieses Tool, wann immer …
  ```

**What belongs here vs. elsewhere.** The description can only carry *pre-call* guidance the model reads when choosing to call the tool (when to call it, how to phrase the query, how to format the answer). It cannot enforce deterministic transforms — anything that must happen reliably (e.g. prefixing the embedding input, filtering by source system) belongs in the tool's code, not its description, because the model may ignore or misapply prose instructions. Keep the description focused on intent and let the code own the mechanics.

---

## Authentication

The HTTP transport requires authentication on the MCP endpoint (`/mcp`). Requests without valid credentials are rejected with **HTTP 401**; `/health` and `/.well-known/*` remain open. Failed attempts that carry a credential are logged (never the credential itself), and after **10 such failures per minute** the client IP is blocked for **5 minutes** (HTTP 429). These thresholds are the defaults; tune them with `MCP_RATE_LIMIT_MAX_FAILURES`, `MCP_RATE_LIMIT_WINDOW_SECONDS`, and `MCP_RATE_LIMIT_BLOCK_SECONDS`. Credential-less requests are not counted — they are the normal first step of the OAuth discovery flow.

> **Rate-limit state is per-process and in-memory.** Across multiple replicas the effective threshold scales with the replica count, and a restart clears it. The client is keyed by IP; behind a reverse proxy that defaults to the **proxy's** IP, collapsing every caller into one bucket. If a trusted proxy sets `X-Forwarded-For`, set `MCP_TRUST_PROXY_HEADERS=true` so the real client IP is used. Enable this **only** behind a proxy that overwrites the header — otherwise clients can spoof it. For a hard, shared limit, enforce rate limiting at the proxy/gateway instead.

Transport must use TLS. Plain `http://` is only allowed when `MCP_PUBLIC_URL` points at localhost and produces an explicit startup warning. When TLS terminates at a reverse proxy, set `MCP_PUBLIC_URL` to the proxy's `https://` URL.

> **`MCP_PUBLIC_URL` is required in the compose stack — set it to the URL clients actually use.** Its value is published verbatim as the RFC 9728 `resource`, so it must match where clients connect or OAuth resource/audience binding breaks. There is **no localhost fallback** in `docker-compose.mcp.yml`: compose refuses to start (`MCP_PUBLIC_URL` unset) until you set it in `.env.mcp`. Use `http://localhost:8090` for local host-based clients, or the reverse-proxy URL (e.g. `https://mcp.example.com`) when a proxy terminates TLS. A bare/stdio run outside Docker still falls back to the localhost default.

stdio transport needs no authentication — the server runs as a local subprocess of the client.

### Mode `apikey` (default)

Set `MCP_API_KEY` (e.g. `openssl rand -hex 32`). Clients authenticate with either header:

```
Authorization: Bearer <key>
X-API-Key: <key>
```

The key is compared in constant time and never written to logs or responses.

### Mode `keycloak` (OAuth 2.1)

The server validates JWT bearer tokens against the configured realm:

```bash
MCP_AUTH_MODE=keycloak
KEYCLOAK_URL=https://id.example.com
KEYCLOAK_REALM=hugo
KEYCLOAK_CLIENT_ID=hugo-mcp     # also the expected token audience
MCP_PUBLIC_URL=https://mcp.example.com
```

- Endpoints are resolved via Keycloak's OIDC discovery (`/.well-known/openid-configuration`); the JWKS public keys are cached and refreshed automatically on key rotation.
- Expired, badly signed, or wrong-audience tokens (not issued for this server) are rejected with 401.
- Requests without a token receive 401 with a `WWW-Authenticate` header pointing at the resource metadata, so conformant MCP clients start the OAuth flow automatically.
- The server exposes `/.well-known/oauth-protected-resource` (RFC 9728) with the authorization server URL, supported scopes (`mcp:tools`, `mcp:prompts`, `mcp:resources`), and the realm's token endpoint.

#### CORS (browser-based clients)

CORS is a **browser-only** policy: it governs whether JavaScript on one web origin may read responses from another. It is *not* an authorization control — server-side clients (curl, Python, Open WebUI) ignore it entirely, and your actual protection is bearer-token verification on every request. It matters only for browser-based MCP/OAuth clients that auto-discover the flow via the well-known document: those send a CORS preflight (`OPTIONS`) first, and without a matching policy the browser aborts before the real request.

- **Closed by default.** With `MCP_CORS_ALLOW_ORIGINS` unset, no cross-origin browser access is allowed. This is deliberate: sensitive data sits behind this server.
- **Opt in per deployment** by listing the exact origin(s) of your browser client, e.g. `MCP_CORS_ALLOW_ORIGINS=["https://chat.example.com"]`. Origins are matched exactly (scheme + host + port) — no wildcards, no substring matching.
- **Never set `*`.** The policy applies to every route, not just the public discovery document. A wildcard is also one config change (adding cookie auth) away from the classic credentialed-wildcard hole where any site can read responses as the victim. The server sends no `Access-Control-Allow-Credentials`, so cookie credentials are never reflected — keep it that way.

**Keycloak of the base stack:** hugoMCP uses the Keycloak of the base stack on the shared `hugo-network`. Its `hugo` realm carries the two MCP OAuth clients (imported from `_docker/keycloak/realm-export.json/realm-export.json`). Point the server at it and enable Keycloak mode in `_docker/.env.mcp`:

> `realm-export.json` is a **template**: besides `hugo-mcp-backend` (below), it ships placeholder secrets for the `openwebui` and `bookstack` clients (`CHANGE_ME_*`) and placeholder user passwords (`change_me_securely`). Replace all of them before the first start, see the [start guide](../../../_docker/README.md#5-keycloak-realm).

```bash
MCP_AUTH_MODE=keycloak
KEYCLOAK_URL=http://keycloak:7080
KEYCLOAK_REALM=hugo
KEYCLOAK_CLIENT_ID=hugo-mcp
```

> **One-time host mapping (required for the local OAuth flow).** The MCP server (in a container) and your host-side CLI/browser must resolve Keycloak to the **same** issuer URL, or the authorization-code flow fails on an issuer/host mismatch. Keycloak's in-container hostname is `keycloak` and it is published on the host at port **7080**. Add this line to your hosts file so `keycloak` resolves on the host too:
>
> ```
> 127.0.0.1 keycloak
> ```
>
> Windows: `C:\Windows\System32\drivers\etc\hosts`; macOS/Linux: `/etc/hosts`. The issuer is then `http://keycloak:7080/realms/hugo` for the container and the host alike. (This is the same mapping the base stack needs for Open WebUI SSO on localhost, see the [start guide](../../../_docker/README.md#5-keycloak-realm).)

> **The realm is imported when the Keycloak container is created.** Keycloak keeps its data inside the container. A change to `realm-export.json` takes effect after the container is recreated (`docker compose --env-file .env.base -f docker-compose.base.yml up -d --force-recreate --no-deps keycloak` in `_docker/`), which also discards changes made in the admin console. A `dev` user is seeded but ships **disabled** with a placeholder password (`change_me_securely`) so a stray import can't become a live login; enable it and set a real password in the admin console to use it locally.

> **Offline tokens for the CLI flow.** CLI clients (Claude Code, OpenCode) request the `offline_access` scope to obtain a refresh token. For this the seeded realm (a) assigns the `offline_access` realm role to every user and (b) lists `offline_access` as an optional client scope on `hugo-mcp-cli`. On a Keycloak that did not import this realm file, set both manually in the admin console — otherwise the flow fails with `invalid_scope` and then `Offline tokens not allowed for the user or client`: **Realm roles / Users → your users → Role mapping → assign `offline_access`**, and **Clients → `hugo-mcp-cli` → Client scopes → add `offline_access` (Optional)**.

**Keycloak client setup** (both preconfigured in the `hugo` realm):

| Client | Type | For |
|---|---|---|
| `hugo-mcp-cli` | **Public**, PKCE S256, no client secret, loopback redirect URIs | CLI clients (OpenCode, Claude Code) |
| `hugo-mcp-backend` | **Confidential**, PKCE S256, client secret | Open WebUI |

The server only accepts a token whose `aud` claim contains `hugo-mcp`. The `hugo-mcp-audience` client scope injects that audience, and it reaches a client one of two ways. Preconfigured clients define their own `defaultClientScopes`, so each MCP-facing one lists `hugo-mcp-audience` explicitly: `hugo-mcp-cli`, `hugo-mcp-backend`, and the `openwebui` client Open WebUI uses for SSO. Dynamically-registered (DCR) clients define no scope list of their own, so they inherit it from the realm's `defaultDefaultClientScopes` (which includes `hugo-mcp-audience`). A client that overrides `defaultClientScopes` without listing it — e.g. `bookstack`, which is not an MCP client — does **not** receive the audience, even though it is a realm default; the realm default only applies to clients that don't define their own list. Replace the `hugo-mcp-backend` secret before the first start.

> **Using an external Keycloak?** Tokens are only accepted if they carry `aud=hugo-mcp`. Add an audience mapper (custom audience `hugo-mcp`) to the clients your users log in with — for Open WebUI token forwarding (below), that is Open WebUI's own SSO client. Package it as a client scope (the bundled realm's `hugo-mcp-audience`) and attach it to each such client; a realm-*default* scope alone only covers clients that don't define their own scope list. Alternatively set `KEYCLOAK_AUDIENCE` to an audience your tokens already carry.

### Mode `both`

Accepts API key **and** Keycloak tokens. Intended as a transition/development path — **do not use in production**.

### Open WebUI: token forwarding

Open WebUI forwards the logged-in user's existing Keycloak token directly when calling MCP tools (token forwarding) — no separate OAuth redirect flow takes place. Two conditions must both hold:

1. **Open WebUI is configured for Keycloak SSO** via `OPENID_PROVIDER_URL` (e.g. `https://id.example.com/realms/hugo/.well-known/openid-configuration`). If it is missing, Open WebUI logs this at startup and has no token to forward — tool calls fail with 401 in `keycloak` mode; use an API key connection (`apikey`/`both`) instead in that case.
2. **The token carries `aud=hugo-mcp`.** A forwarded token is the one Open WebUI obtained at login, issued for *its own* SSO client (`openwebui`) — not `hugo-mcp-backend`. That client must therefore add the `hugo-mcp` audience, or the server rejects the forwarded token with 401. In the bundled realm the `openwebui` client lists `hugo-mcp-audience` explicitly in its `defaultClientScopes` (a realm-default scope would not suffice: every preconfigured client here defines its own scope list, so the realm default is bypassed — see the audience note above). For an external Keycloak, stamp the same `aud=hugo-mcp` on Open WebUI's SSO-client tokens — either package it as a client scope (as the bundled realm does) or, for a one-off, add an `oidc-audience-mapper` directly to that client; both emit the identical claim.

### Dynamic Client Registration (DCR)

Some clients register themselves with the authorization server instead of using a pre-provisioned client: self-registering CLI clients (Claude Code, OpenCode) and Open WebUI when its MCP connection runs the full OAuth flow rather than [token forwarding](#open-webui-token-forwarding). For these, the server exposes two unauthenticated endpoints so the whole handshake resolves against the MCP origin:

- `POST /register` — proxies [RFC 7591](https://www.rfc-editor.org/rfc/rfc7591) Dynamic Client Registration to Keycloak's `clients-registrations/openid-connect` endpoint and relays its status and body verbatim.
- `GET /.well-known/oauth-authorization-server` — proxies Keycloak's [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414) authorization-server metadata, rewriting `registration_endpoint` to this server's `/register`. Clients derive the DCR URL from this document (or as `{mcp_base}/register`), so without the rewrite they would be sent to a Keycloak address they may not be able to reach.

Both carry no credential — a client registering does not have one yet — so they are exempt from the auth gate, alongside `/health` and `/.well-known/oauth-protected-resource`. Keycloak, not the MCP server, decides whether to accept a registration.

> **DCR clients may not receive the audience — prefer pinning a pre-provisioned client.** Although `hugo-mcp-audience` is a realm-default scope, a self-registered client's token has been observed to come back with `aud=None` (the anonymous registration policy restricts what a DCR client is granted). The server then rejects it with 401 and the retries trip the rate limiter (429). For CLI clients, pin the pre-provisioned public `hugo-mcp-cli` client instead of relying on DCR — see [OpenCode](#opencode). Reserve DCR for clients that cannot be pinned (e.g. Open WebUI's full-flow connection).

> **Security: this enables anonymous client registration on the `hugo` realm.** DCR without a pre-issued initial access token requires Keycloak's *anonymous* client-registration policy to permit it, so the bundled realm omits the default **Trusted Hosts** policy from its anonymous policies (it is kept on the *authenticated* provider). Any party that can reach `/register` can then register a client. The exposure is bounded, not open-ended: the anonymous policies still cap the realm at 200 clients, restrict new clients to default scopes only, disable full-scope, and require consent — so a self-registered client cannot grant itself scopes or audiences beyond the realm defaults. That 200-client cap is itself a denial-of-service surface (fill it and legitimate clients can no longer register), so `/register` carries an independent per-IP request-rate limit (`MCP_REGISTER_RATE_LIMIT_MAX_REQUESTS` / `MCP_REGISTER_RATE_LIMIT_WINDOW_SECONDS`, default 20/60s) that returns HTTP 429 above the cap — separate from the failed-auth limiter, since a registration flood carries no credential. Assess this trade-off for internet-facing deployments; to disable DCR, restore the anonymous Trusted Hosts policy (registrations then fail with 401/403 and clients must be pre-provisioned).

> **Applying the policy.** The anonymous client-registration policies ship in `realm-export.json` (`components`), so they take effect when the realm file is imported. On a Keycloak that did not import this file, remove the anonymous **Trusted Hosts** policy manually — **Realm settings → Client registration → Anonymous access policies → delete "Trusted Hosts"** — or via `kcadm`; otherwise `/register` forwards the request and Keycloak rejects it.

---

## Running the Server

### Option A — Local (HTTP)

```bash
uv run python src/server.py
# Server starts on http://localhost:8090
```

### Option B — Local (stdio, for direct subprocess use)

```bash
MCP_TRANSPORT=stdio uv run python src/server.py
```

### Option C — Docker

```bash
docker build -t hugo-mcp .
docker run --env-file .env -p 8090:8090 hugo-mcp
```

---

## Client Configuration

### Claude Code

Add to `.mcp.json` in your project root, or to `~/.claude/settings.json` for global use.

> The URL is `http://<host>:<port>/mcp`. For a local server `<host>` is
> `localhost` and `<port>` is `MCP_SERVER_PORT` (default `8090`). For a remote
> deployment use the deployment's host and its published port (often behind a
> reverse proxy on `80`/`443`, in which case there is no explicit port).

**HTTP (server already running):**

```json
{
  "mcpServers": {
    "hugo": {
      "type": "http",
      "url": "http://<host>:<port>/mcp",
      "headers": {
        "Authorization": "Bearer <your MCP_API_KEY>"
      }
    }
  }
}
```

In `keycloak` mode, omit the `headers` block — the client discovers the OAuth flow automatically via the 401 `WWW-Authenticate` header and the `/.well-known/oauth-protected-resource` metadata (use the public `hugo-mcp-cli` client with PKCE; no client secret).

**stdio (server started automatically by Claude Code):**

```json
{
  "mcpServers": {
    "hugo": {
      "command": "uv",
      "args": ["run", "python", "src/server.py"],
      "cwd": "/absolute/path/to/mcp/hugo-mcp",
      "env": {
        "MCP_TRANSPORT": "stdio",
        "MCP_TOOLS": "[\"search_knowledge\"]",
        "LITELLM_BASE_URL": "http://localhost:4000/v1",
        "LITELLM_API_KEY": "your-litellm-api-key",
        "QDRANT_URL": "http://localhost:6333",
        "QDRANT_COLLECTION_NAME": "documents"
      }
    }
  }
}
```

After saving, run `/mcp` in Claude Code to verify the server is connected.

### OpenCode

OpenCode uses its own config schema (`opencode.json`), not the Claude Code `mcpServers` format. In `apikey` mode, pass the key via `headers`. In `keycloak` mode, **pin the OAuth client to `hugo-mcp-cli`** — do not rely on the automatic flow alone:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "hugo": {
      "type": "remote",
      "url": "http://<host>:<port>/mcp",
      "oauth": {
        "clientId": "hugo-mcp-cli",
        "scope": "openid mcp:tools mcp:prompts mcp:resources offline_access"
      }
    }
  }
}
```

> **Why pin `clientId`.** Without an `oauth.clientId`, OpenCode registers a fresh anonymous client via [DCR](#dynamic-client-registration-dcr) on every auth. Such a client does not reliably receive the `hugo-mcp-audience` scope, so its token carries no `aud=hugo-mcp` and the server rejects it with 401; OpenCode's retries then trip the failed-auth rate limiter and it surfaces as a 429. Pinning `clientId` to the pre-provisioned public `hugo-mcp-cli` client (PKCE, no secret) makes the token carry the audience and the handshake succeed. The OAuth field is `oauth.clientId` (camelCase), not `client_id`.

### Claude Desktop

Edit `claude_desktop_config.json` (Settings → Developer → Edit Config; on Windows
`%APPDATA%\Claude\claude_desktop_config.json`, on macOS
`~/Library/Application Support/Claude/claude_desktop_config.json`). It uses the
same `mcpServers` schema as above — use the **stdio** block for a locally
launched server, or add the running server as a **Custom Connector** (Settings →
Connectors) pointing at `http://<host>:<port>/mcp` for HTTP. Restart Claude
Desktop after editing the file.

### OpenWebUI

> **Requires OpenWebUI ≥ v0.9.6.** Earlier versions (e.g. v0.9.2) have a broken
> MCP verify/save path and the connection will fail with a generic
> "Connection failed" toast and no detail.

In the OpenWebUI Admin Panel, go to **Settings → Tools → Manage Tool Servers**
and click **+** to add a connection. Set **all** of the following — the form
default host (`localhost`) will *not* work:

| Field | Value |
|---|---|
| **Type** | `MCP Streamable HTTP` |
| **URL** | `http://<mcp-host>:8090/mcp` |
| **Auth** | `Bearer` with your `MCP_API_KEY` (`apikey`/`both` mode) — leave unset in `keycloak` mode, see below |

**`<mcp-host>` is critical:**

- **OpenWebUI running in Docker** (the normal case): use the MCP **container
  hostname**, e.g. `http://local-hugo-mcp:8090/mcp`. Do **not** use `localhost`
  — from inside the OpenWebUI container that resolves to OpenWebUI itself, not
  the MCP server. Both containers must share a Docker network (the compose stack
  attaches the MCP to `hugo-network`, where OpenWebUI lives).
- **OpenWebUI running on the host** (not in Docker): `http://localhost:8090/mcp`
  works, since the MCP port is published to the host.

In `keycloak` mode, leave the connection auth unset — Open WebUI forwards the
logged-in user's Keycloak token automatically (see [Open WebUI: token
forwarding](#open-webui-token-forwarding)).

After saving you should see a green **"Connection successful"** toast. The
enabled tools are then available to all models in OpenWebUI.

> **Important — set Function Calling to "Native" per model.** For a model to
> actually *receive* the MCP tool **descriptions** (not just be able to call the
> tools), its Function Calling mode must be **Native**. Set it per model under
> **Admin Panel → Settings → Models → <model> → Advanced Parameters →
> Function Calling** (`Default` or `Native`); this overrides the global default
> for that model only. In the default/"Legacy" mode OpenWebUI mediates tools via
> its own prompt and the tool description never reaches the model — the tool is
> still callable, but the model behaves as if it has no knowledge of the tool's
> description or usage guidance.

### Cursor / Other MCP Clients

Any client that supports MCP can connect using the HTTP URL `http://<host>:<port>/mcp` (default port `8090`; differs for remote deployments) — with the API key header or OAuth — or via stdio subprocess configuration.

---

## Adding a New Tool

1. Create `src/tools/my_tool.py` with a factory function:

```python
from config import McpConfig

def create_my_tool(config: McpConfig):
    def my_tool(input: str) -> str:
        """One-line description shown to the LLM.

        Longer explanation of when to use this tool and what it returns.

        Args:
            input: Description of the parameter.

        Returns:
            Description of the return value.
        """
        # implementation
        return "result"

    return my_tool
```

2. Register it in `src/server.py`:

```python
from tools.my_tool import create_my_tool

TOOL_REGISTRY = {
    "search_knowledge": create_search_knowledge_tool,
    "my_tool": create_my_tool,           # ← add here
}
```

3. Enable it in `.env`:

```bash
MCP_TOOLS=["search_knowledge", "my_tool"]
```

**Tips for good tool descriptions:**
- The docstring is what the LLM reads to decide when to call the tool — be specific
- Describe the *use case*, not the implementation
- Keep the one-liner under 80 characters

---

## Project Structure

```
mcp/hugo-mcp/
├── src/
│   ├── server.py          # Entry point — creates FastMCP server, registers tools
│   ├── config.py          # All configuration via Pydantic BaseSettings
│   ├── auth/              # Authentication (split by responsibility)
│   │   ├── verification.py   # API-key / Keycloak token verification, OIDC discovery, providers
│   │   ├── rate_limit.py     # Failed-attempt / request rate limiters, ASGI auth gate
│   │   └── transport.py      # TLS transport policy
│   └── tools/
│       └── search_knowledge.py   # search_knowledge — Qdrant vector search
├── tests/                 # pytest suite (config, tools, endpoints, auth, logging)
├── samples/
│   └── .env.wiki          # Pre-configured wiki instance
├── Dockerfile             # Multi-stage build, HTTP transport, port 8090
├── .env.example           # Full documentation of all variables
└── pyproject.toml         # Dependencies: fastmcp, qdrant-client, httpx, pydantic-settings
```

---

## Troubleshooting

### Server starts but no tools appear in the client

Check that `MCP_TOOLS` is set and contains valid tool names:

```bash
MCP_TOOLS=["search_knowledge"]    # correct
MCP_TOOLS=search_knowledge        # wrong — must be a JSON list
```

### `search_knowledge` fails at startup

The tool validates its required variables on startup and fails fast if any are
missing. Check the log output for a message like:

```
search_knowledge tool requires these environment variables: QDRANT_URL, QDRANT_COLLECTION_NAME
```

Set the listed variables in your `.env` (or point the server at a running Qdrant
and LiteLLM instance) and restart.

### Claude Code does not pick up the server

- For HTTP transport: verify the server is running with `curl http://localhost:8090/mcp`
- For stdio transport: check that the `cwd` path in `.mcp.json` is absolute and correct
- Run `/mcp` in Claude Code to see the connection status and any error messages

### OpenWebUI: "Connection failed" with no detail

Work through these in order — each was a real cause:

1. **Version.** MCP connections require OpenWebUI **≥ v0.9.6**. v0.9.2 fails to
   save/verify MCP servers. Check the running tag.
2. **Auth.** In `apikey` mode the entry needs `Bearer` together with your `MCP_API_KEY`. `Bearer` with an empty key field sends a broken `Authorization` header.
3. **URL host.** From a Dockerised OpenWebUI, `localhost` points at OpenWebUI
   itself. Use the MCP container hostname (`http://local-hugo-mcp:8090/mcp`) and
   ensure both containers share a network.
4. **Connection type.** The saved entry must be `type: mcp`, not `openapi`. If
   OpenWebUI tries to fetch `/mcp/openapi.json` (visible in its logs), the entry
   was stored as an OpenAPI tool server. Delete it and re-add, confirming the
   **Type** is `MCP Streamable HTTP`.

The underlying error is logged at `debug` level inside the OpenWebUI container,
so it does not appear by default. To see it, set `GLOBAL_LOG_LEVEL=DEBUG` on the
OpenWebUI service and re-check `docker logs`.

### OpenWebUI: tool is callable but the model ignores its description

Symptom: the tool gets called and returns results, but the model behaves as if
it has no usage guidance — e.g. asked "what's in the tool's description?" it
answers that it has no access to the internal tool description. The server is
delivering the description correctly; the cause is the model's **Function
Calling** mode.

Set Function Calling to **Native** for that model: **Admin Panel → Settings →
Models → <model> → Advanced Parameters → Function Calling**. This is a per-model
setting that overrides the global default. In the default/"Legacy" mode
OpenWebUI passes tools through its own prompt and the description does not reach
the model.

### Qdrant search returns no results

- Check that the collection name in `QDRANT_COLLECTION_NAME` matches the one in Qdrant
- Lower or remove `QDRANT_SCORE_THRESHOLD` to return more results
- Verify the `EMBEDDING_MODEL` matches the model used when the data was indexed
