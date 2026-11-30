"""
Hugo MCP Server entry point.

Starts a FastMCP server with tools selected via the MCP_TOOLS environment
variable. Each tool is initialised with the shared McpConfig so all credentials
and connection parameters come from environment variables.

Supported transports:
  streamable-http  — HTTP server (default, recommended for Docker deployments)
  stdio            — stdin/stdout (recommended for local subprocess use with
                     Claude Code, OpenCode, Cursor, etc.)

Usage:
  python src/server.py
"""

import json
import logging
import sys
import time

import uvicorn
from auth import (
    AuthGateMiddleware,
    RateLimiter,
    RequestRateLimiter,
    build_auth_provider,
    check_transport_security,
)
from config import McpConfig
from fastmcp import FastMCP
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from tools.search_knowledge import create_search_knowledge_tool

# ── Logging ───────────────────────────────────────────────────────────────────


class _JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects for log aggregators."""

    # UTC, so all instances emit comparable timestamps regardless of host TZ.
    converter = staticmethod(time.gmtime)

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        """Return an ISO-8601 UTC timestamp with millisecond precision.

        The default Formatter does not support sub-second precision via strftime
        (`%f` is invalid for time.strftime), so we append record.msecs manually.
        """
        ct = self.converter(record.created)
        base = time.strftime("%Y-%m-%dT%H:%M:%S", ct)
        return f"{base}.{int(record.msecs):03d}+00:00"

    def format(self, record: logging.LogRecord) -> str:
        entry: dict = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(_JsonFormatter())
logging.root.setLevel(logging.INFO)
logging.root.addHandler(_handler)
logger = logging.getLogger(__name__)

# ── Tool registry ─────────────────────────────────────────────────────────────
# Maps the tool name (used in MCP_TOOLS env var) to its factory function.
# Each factory receives the McpConfig and returns the tool callable.

TOOL_REGISTRY = {
    "search_knowledge": create_search_knowledge_tool,
}


def create_server(config: McpConfig) -> FastMCP:
    """Instantiate and configure the FastMCP server.

    Iterates over MCP_TOOLS, looks up the factory in TOOL_REGISTRY, creates the
    tool, and registers it with the server. Unknown tool names produce a warning
    and are skipped; invalid tool config raises an error immediately at startup.

    Args:
        config: Loaded McpConfig instance.

    Returns:
        Configured FastMCP instance ready to run.
    """
    # Authentication protects the HTTP endpoint; stdio runs as a local
    # subprocess of the client and needs none.
    auth = (
        build_auth_provider(config)
        if config.mcp_transport == "streamable-http"
        else None
    )
    mcp = FastMCP(
        config.mcp_server_name,
        version=config.mcp_server_version,
        auth=auth,
    )

    # FastMCP advertises the `tools.listChanged` capability in the initialize
    # response and emits a `notifications/tools/list_changed` to connected
    # clients whenever a tool is added/removed at runtime (mcp.add_tool /
    # remove_tool). This server currently registers tools once at startup, so
    # the notification only fires if tools are mutated later. The capability
    # itself is always present, which is what MCP clients inspect.

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "server": config.mcp_server_name,
                "version": config.mcp_server_version,
            }
        )

    if not config.mcp_tools:
        logger.warning(
            "MCP_TOOLS is empty — server will start with no tools. "
            "Set MCP_TOOLS=[\"search_knowledge\"] (or other tools) in your .env file."
        )

    for tool_name in config.mcp_tools:
        factory = TOOL_REGISTRY.get(tool_name)
        if factory is None:
            logger.warning(
                f"Unknown tool '{tool_name}' in MCP_TOOLS — skipping. "
                f"Available tools: {list(TOOL_REGISTRY)}"
            )
            continue
        try:
            tool_fn = factory(config)
            mcp.add_tool(tool_fn)
            logger.info(f"Registered tool: {tool_name}")
        except ValueError as exc:
            logger.error(f"Failed to initialise tool '{tool_name}': {exc}")
            raise

    return mcp


def create_http_app(config: McpConfig) -> AuthGateMiddleware:
    """Build the ASGI app for the HTTP transport.

    The FastMCP app (with token verification) is wrapped in AuthGateMiddleware,
    which adds rate limiting, X-API-Key header support, and failed-attempt
    logging. The wrapper must sit outside the FastMCP app because FastMCP's
    bearer extraction runs in its outermost middleware.
    """
    mcp = create_server(config)
    app = mcp.http_app()
    # Answer the CORS preflight (OPTIONS) for browser-based clients; without it
    # the browser gets Starlette's default 405 and aborts before the real GET.
    # Closed by default (empty origin list → not mounted): cross-origin browser
    # access is opt-in per deployment. allow_credentials is left unset — auth is
    # bearer-token, not cookie-based — so a permissive origin can't leak
    # credentialed responses.
    if config.mcp_cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.mcp_cors_allow_origins,
            # Streamable-HTTP MCP: POST /mcp for messages, GET for the SSE
            # stream, DELETE to end a session.
            allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
            allow_headers=["*"],
            # The server returns the session id in this response header on
            # initialize; a browser client can't read it (and so can't continue
            # the session) unless it is explicitly exposed.
            expose_headers=["Mcp-Session-Id"],
        )
    rate_limiter = RateLimiter(
        max_failures=config.rate_limit_max_failures,
        window_seconds=config.rate_limit_window_seconds,
        block_seconds=config.rate_limit_block_seconds,
    )
    # Independent request-rate cap on the unauthenticated /register endpoint,
    # bounding registration-flood DoS on the OAuth bootstrap.
    register_limiter = RequestRateLimiter(
        max_requests=config.register_rate_limit_max_requests,
        window_seconds=config.register_rate_limit_window_seconds,
    )
    # Scope the expired-token exemption to JWTs minted for this resource. Read
    # from the provider so the values match the verifier's; absent in apikey
    # mode, where credentials are not JWTs.
    provider = getattr(mcp, "auth", None)
    return AuthGateMiddleware(
        app,
        accept_api_key_header=config.mcp_auth_mode in ("apikey", "both"),
        trust_proxy_headers=config.mcp_trust_proxy_headers,
        rate_limiter=rate_limiter,
        register_limiter=register_limiter,
        expected_issuer=getattr(provider, "expected_issuer", None),
        expected_audience=getattr(provider, "expected_audience", None),
    )


if __name__ == "__main__":
    config = McpConfig()

    logger.info(
        f"Starting Hugo MCP Server '{config.mcp_server_name}' v{config.mcp_server_version}"
    )
    logger.info(f"Transport: {config.mcp_transport}")
    logger.info(f"Enabled tools: {config.mcp_tools or '(none)'}")

    if config.mcp_transport == "streamable-http":
        check_transport_security(config)
        logger.info(f"Auth mode: {config.mcp_auth_mode}")
        app = create_http_app(config)
        logger.info(f"Listening on {config.mcp_server_host}:{config.mcp_server_port}")
        # log_config=None leaves uvicorn's loggers unconfigured so records
        # propagate to the root JSON handler set up above.
        uvicorn.run(
            app,
            host=config.mcp_server_host,
            port=config.mcp_server_port,
            log_config=None,
        )
    else:
        mcp = create_server(config)
        mcp.run(transport=config.mcp_transport)
