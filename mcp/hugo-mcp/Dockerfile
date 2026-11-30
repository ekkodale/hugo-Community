# Multi-stage build for the Hugo MCP Server
# Stage 1: Resolve and install dependencies
# Both stages use the same Alpine (musl) base so the venv built here is
# binary-compatible with the runtime stage.
FROM python:3.13-alpine AS builder

WORKDIR /build

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy project manifest and resolve dependencies into a requirements file
COPY pyproject.toml ./
RUN uv pip compile --python-version=3.13 pyproject.toml -o requirements.txt

# Install into an isolated virtual environment
RUN uv venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN uv pip install -r requirements.txt

# Install the application package itself (no deps — already resolved above) so
# its version metadata is available at runtime via importlib.metadata. This keeps
# pyproject.toml the single source of truth for the version reported by the server.
COPY src/ ./src/
RUN uv pip install --no-deps .

# Stage 2: Lean runtime image
FROM python:3.13-alpine

WORKDIR /app

# Copy virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application source
COPY src/ ./src/

# Run as non-root user (BusyBox adduser/addgroup syntax on Alpine)
RUN addgroup -S mcp && adduser -S -G mcp mcp
USER mcp

# Default transport for Docker deployments is HTTP
ENV MCP_TRANSPORT=streamable-http
ENV MCP_SERVER_HOST=0.0.0.0
ENV MCP_SERVER_PORT=8090

EXPOSE 8090

# Health check — verifies the HTTP endpoint is responding
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "\
import urllib.request, os; \
port = int(os.environ.get('MCP_SERVER_PORT', '8090')); \
urllib.request.urlopen(f'http://localhost:{port}/health', timeout=5)" || exit 1

ENTRYPOINT ["python", "src/server.py"]
