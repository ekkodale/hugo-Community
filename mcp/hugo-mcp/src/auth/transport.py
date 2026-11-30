"""Transport security policy for the Hugo MCP Server (HTTP transport)."""

import logging
from urllib.parse import urlparse

from config import McpConfig

logger = logging.getLogger(__name__)

_LOCAL_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}


def check_transport_security(config: McpConfig) -> None:
    """Enforce the TLS policy for the HTTP transport.

    Transport must use TLS. Plaintext HTTP is only permitted when the public
    URL points at localhost (development) and then produces an explicit startup
    warning. When TLS terminates at a reverse proxy, MCP_PUBLIC_URL must be the
    proxy's https:// URL.
    """
    url = urlparse(config.mcp_public_url)
    if url.scheme == "https":
        return
    if url.hostname in _LOCAL_HOSTNAMES:
        logger.warning(
            f"MCP_PUBLIC_URL={config.mcp_public_url} uses unencrypted HTTP — "
            "acceptable for localhost development only. Use TLS (https://) for "
            "any non-local deployment."
        )
        return
    raise SystemExit(
        f"Refusing to start: MCP_PUBLIC_URL={config.mcp_public_url} is "
        "unencrypted (http://) and not localhost. Transport must use TLS — set "
        "MCP_PUBLIC_URL to an https:// URL (TLS may terminate at a reverse proxy)."
    )
