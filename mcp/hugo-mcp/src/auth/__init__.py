"""
Authentication for the Hugo MCP Server (HTTP transport).

Two credential types, selected via MCP_AUTH_MODE:
  apikey    — static API key from MCP_API_KEY, sent as 'Authorization: Bearer <key>'
              or 'X-API-Key: <key>'
  keycloak  — OAuth 2.1 bearer tokens (JWT) issued by a Keycloak realm
  both      — accepts either; transition/development path, not for production

Token verification plugs into FastMCP's auth layer (FastMCP(..., auth=provider)),
which rejects unauthenticated requests to the MCP endpoint with HTTP 401 and a
WWW-Authenticate header. On top of that, AuthGateMiddleware adds failed-attempt
logging and rate limiting. /health and /.well-known/* remain unauthenticated.

The implementation is split across three modules by responsibility:
  verification — token verifiers, OIDC discovery, providers (this is the auth
                 decision and the OAuth metadata surface)
  rate_limit   — failed-attempt/request rate limiters and the ASGI auth gate
  transport    — the TLS policy enforced at startup

This module re-exports their public names so ``from auth import X`` keeps working.
"""

from auth.rate_limit import (
    AuthGateMiddleware,
    RateLimiter,
    RequestRateLimiter,
    _is_expired_jwt,
)
from auth.transport import check_transport_security
from auth.verification import (
    MCP_SCOPES,
    ApiKeyOrKeycloakProvider,
    ApiKeyVerifier,
    KeycloakProvider,
    build_auth_provider,
    discover_oidc_endpoints,
)

__all__ = [
    "MCP_SCOPES",
    "ApiKeyOrKeycloakProvider",
    "ApiKeyVerifier",
    "AuthGateMiddleware",
    "KeycloakProvider",
    "RateLimiter",
    "RequestRateLimiter",
    "build_auth_provider",
    "check_transport_security",
    "discover_oidc_endpoints",
    "_is_expired_jwt",
]
