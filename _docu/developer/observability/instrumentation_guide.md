# Langfuse observability and instrumentation guide

This guide explains the observability part of the hugo base stack and how a service sends traces to Langfuse.

## Overview

Langfuse collects traces of model calls: prompts and completions, token usage, latency and errors. The base stack (`_docker/docker-compose.base.yml`) contains these components:

| Container | Role |
| --- | --- |
| `local-langfuse` | Langfuse web interface and API, published on port 3001 |
| `local-langfuse-worker` | Processes incoming events in the background |
| `local-langfuse-db` | Postgres for the metadata |
| `local-langfuse-clickhouse` | ClickHouse for traces |
| `local-langfuse-redis` | Queue and cache |
| `local-openwebui-seaweedfs` | S3 object store, Langfuse uses the bucket `langfuse` for events and media |
| `local-otel-collector` | OpenTelemetry collector, receives OTLP on the ports 4317 (gRPC) and 4318 (HTTP) and forwards traces to Langfuse |

The API keys of Langfuse are created in its interface after the first start. The [start guide](../../../_docker/README.md#langfuse-keys) describes this step and the variables `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_OTEL_AUTH_HEADER` in `_docker/.env.base`.

## Architecture

There are three ways to send traces:

```
┌─────────────────────────────────────────────────────────────────┐
│                     Integration Methods                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. LiteLLM (Built-in Callbacks)                                │
│     LiteLLM → Langfuse API                                      │
│     • Covers every request that goes through LiteLLM            │
│                                                                 │
│  2. OpenTelemetry Collector (OTLP)                              │
│     Your Service → OTel Collector → Langfuse                    │
│     • Send OTLP traces to the collector                         │
│     • The collector authenticates and forwards to Langfuse      │
│                                                                 │
│  3. Langfuse SDK (Direct)                                       │
│     Your Service → Langfuse API                                 │
│     • Direct integration with the Langfuse SDK                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

Use method 1 for everything that calls a model through LiteLLM, method 2 for services that speak OpenTelemetry, and method 3 when a service needs Langfuse features such as sessions, scores or user feedback.

## Method 1: LiteLLM callbacks

LiteLLM has Langfuse support through callbacks. They are switched on in [`_docker/config/litellm-config.yaml`](../../../_docker/config/litellm-config.yaml):

```yaml
litellm_settings:
    drop_params: True
    success_callback: ["langfuse"]
    failure_callback: ["langfuse"]
```

The Compose file passes `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` from `.env.base` to LiteLLM and sets `LANGFUSE_HOST`, the address of Langfuse inside the Docker network.

With the callbacks, a trace of a request through LiteLLM contains:

- Model name and provider
- Input prompt/messages
- Generated completion
- Token counts (prompt, completion, total)
- Request/response timestamps
- Latency
- Errors and exceptions

This covers Open WebUI, the embedding requests of the data ingestion and of hugoMCP, n8n workflows that use LiteLLM, and any service of your own that uses `http://localhost:4000` (from the host) or `http://local-litellm:4000` (inside the Docker network) as OpenAI-compatible endpoint.

Check the variables LiteLLM received:

```bash
docker exec local-litellm env | grep LANGFUSE
```

To run LiteLLM without reporting to Langfuse, remove the two callback lines from `litellm-config.yaml` and recreate the LiteLLM container.

## Method 2: OpenTelemetry collector (OTLP)

Services send OTLP traces to the collector. The collector adds common attributes, batches the spans and forwards them to Langfuse.

```
Your Service → OTLP (HTTP/gRPC) → OTel Collector → Langfuse API
```

### Collector configuration

[`_docker/config/otel-collector-config.yaml`](../../../_docker/config/otel-collector-config.yaml) defines the pipeline. The relevant parts:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  otlphttp/langfuse:
    endpoint: ${env:LANGFUSE_OTEL_ENDPOINT}
    headers:
      Authorization: "Basic ${env:LANGFUSE_OTEL_AUTH_HEADER}"
    compression: gzip

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlphttp/langfuse, debug]
```

- The Compose file sets `LANGFUSE_OTEL_ENDPOINT` to `http://local-langfuse:3000/api/public/otel`.
- `LANGFUSE_OTEL_AUTH_HEADER` is the Base64 form of `public key:secret key`, see the [start guide](../../../_docker/README.md#langfuse-keys).
- The `resource` processor sets `service.namespace=hugo-community` and `deployment.environment` (from `OTEL_RESOURCE_ENVIRONMENT`, default `local`) on everything it receives.
- Only traces are forwarded to Langfuse. Metrics and logs end in the debug output of the collector.

### Collector endpoints

Inside the Docker network:

- HTTP: `http://local-otel-collector:4318`
- gRPC: `local-otel-collector:4317`

From the host:

- HTTP: `http://localhost:4318`
- gRPC: `localhost:4317`
- Health check: `http://localhost:13133/health`

### Sending traces from a service

A service in its own Compose file joins the network of the base stack and gets the standard OpenTelemetry variables:

```yaml
services:
    your-service:
        image: your-service:latest
        environment:
            - OTEL_EXPORTER_OTLP_ENDPOINT=http://local-otel-collector:4318
            - OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
            - OTEL_SERVICE_NAME=your-service-name
        networks:
            - hugo-network

networks:
    hugo-network:
        external: true
        name: hugo-community_hugo-network
```

Most frameworks support OpenTelemetry through these variables. A Python service can be instrumented without code changes:

```dockerfile
FROM python:3.13-slim

# Install OpenTelemetry auto-instrumentation
RUN pip install opentelemetry-distro opentelemetry-exporter-otlp

# Auto-instrument on startup
CMD ["opentelemetry-instrument", "uvicorn", "main:app", "--host", "0.0.0.0"]
```

### Testing the path

[`_docker/scripts/test_otel_trace.py`](../../../_docker/scripts/test_otel_trace.py) sends three test traces (a model request, a retrieval flow and an error) to the collector. Run it from `_docker/` on the host:

```bash
pip install -r scripts/requirements-otel-test.txt
python scripts/test_otel_trace.py
```

The script ends with `SUCCESS: All test traces sent!`. The traces of the service `hugo-otel-test` appear in Langfuse under **Tracing**. `--endpoint` and `--service-name` change the target and the service name.

Check the collector:

```bash
curl http://localhost:13133/health
docker logs local-otel-collector --tail 50
```

## Method 3: Langfuse SDK

A service that uses the Langfuse SDK talks to the Langfuse API directly. Give it the keys and the address of Langfuse:

```yaml
services:
    your-python-service:
        environment:
            - LANGFUSE_SECRET_KEY=sk-lf-your-secret-key
            - LANGFUSE_PUBLIC_KEY=pk-lf-your-public-key
            - LANGFUSE_HOST=http://local-langfuse:3000
```

From the host the address is `http://localhost:3001`. The [Langfuse SDK documentation](https://langfuse.com/docs/sdk/python) describes tracing of model calls, decorators, sessions and scores for the SDK version you install.

## Accessing traces in Langfuse

1. Open `http://localhost:3001` and select your project.
2. Open **Tracing** in the sidebar.

Each trace shows:

- **Timeline**: Visual representation of spans and their duration
- **Metadata**: Service name, environment, model info
- **I/O**: Full prompt and completion text
- **Usage**: Token counts and costs
- **Attributes**: Custom metadata you set

## Configuration reference

| File | Contents |
| --- | --- |
| `_docker/docker-compose.base.yml` | The Langfuse services, the collector and the Langfuse variables of LiteLLM |
| `_docker/config/litellm-config.yaml` | Models and the Langfuse callbacks |
| `_docker/config/otel-collector-config.yaml` | Receivers, processors and exporters of the collector |
| `_docker/config/clickhouse-config.xml` | Listen configuration of ClickHouse |
| `_docker/.env.base` | Secrets and settings, see below |

Variables in `.env.base`:

| Variable | Purpose |
| --- | --- |
| `LANGFUSE_IMAGE_TAG`, `LANGFUSE_CLICKHOUSE_IMAGE_TAG`, `OTEL_COLLECTOR_IMAGE_TAG` | Image versions |
| `LANGFUSE_PORT`, `LANGFUSE_URL`, `LANGFUSE_BASE_URL` | Host port and public address of Langfuse (default `http://localhost:3001`) |
| `LANGFUSE_DB_PASSWORD`, `LANGFUSE_CLICKHOUSE_PASSWORD`, `LANGFUSE_REDIS_AUTH` | Passwords of the databases |
| `LANGFUSE_S3_SECRET_ACCESS_KEY` | Secret of the Langfuse identity in SeaweedFS |
| `LANGFUSE_NEXTAUTH_SECRET`, `LANGFUSE_SALT`, `LANGFUSE_ENCRYPTION_KEY` | Security keys of Langfuse. The encryption key is 64 hexadecimal characters (`openssl rand -hex 32`). |
| `LANGFUSE_AUTH_DISABLE_SIGNUP` | `true` closes the registration |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | API keys created in the Langfuse interface |
| `LANGFUSE_OTEL_AUTH_HEADER` | Base64 form of `public key:secret key` for the collector |
| `OTEL_GRPC_PORT`, `OTEL_HTTP_PORT`, `OTEL_HEALTH_PORT` | Host ports of the collector (defaults `4317`, `4318`, `13133`) |
| `OTEL_RESOURCE_ENVIRONMENT` | Value of the attribute `deployment.environment` (default `local`) |

## Troubleshooting

### No traces from LiteLLM

1. Check that Langfuse runs: `docker ps --filter name=langfuse`
2. Check the variables in the LiteLLM container: `docker exec local-litellm env | grep LANGFUSE`. The keys must be the ones from the Langfuse project, and the host name in `LANGFUSE_HOST` must be the container name of Langfuse.
3. Check the LiteLLM log: `docker logs local-litellm | grep -i langfuse`
4. Check that the API keys in `.env.base` belong to the project you look at in Langfuse.

### No traces through the collector

1. Check the health of the collector: `curl http://localhost:13133/health`
2. Check its log for authentication errors or failed exports: `docker logs local-otel-collector --tail 50`
3. Run the test script from the section above.

### The collector logs `401 Unauthorized`

`LANGFUSE_OTEL_AUTH_HEADER` does not match the API keys. Generate it again from the current keys, enter it in `.env.base` and start the base stack again:

```bash
docker compose --env-file .env.base -f docker-compose.base.yml up -d
```

### Port conflicts

Change `LANGFUSE_PORT`, `OTEL_HTTP_PORT`, `OTEL_GRPC_PORT` or `OTEL_HEALTH_PORT` in `.env.base`. With a different `LANGFUSE_PORT` also adjust `LANGFUSE_URL` and `LANGFUSE_BASE_URL`.

## References

- [Langfuse documentation](https://langfuse.com/docs)
- [LiteLLM Langfuse integration](https://docs.litellm.ai/docs/observability/langfuse_integration)
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/)
- [Langfuse Python SDK](https://langfuse.com/docs/sdk/python)
- [Start guide](../../../_docker/README.md)
