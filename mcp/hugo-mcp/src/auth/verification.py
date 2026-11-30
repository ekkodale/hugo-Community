"""Token verification and OAuth metadata for the Hugo MCP Server.

Two credential types plug into FastMCP's auth layer (FastMCP(..., auth=provider)),
selected via MCP_AUTH_MODE:
  apikey    — static API key from MCP_API_KEY (ApiKeyVerifier)
  keycloak  — OAuth 2.1 bearer tokens (JWT) issued by a Keycloak realm
              (KeycloakProvider)
  both      — accepts either (ApiKeyOrKeycloakProvider); transition/development
              path, not for production

KeycloakProvider also serves the RFC 9728 protected-resource metadata and proxies
RFC 7591 DCR / RFC 8414 AS metadata so DCR-driven clients bootstrap against this
origin. build_auth_provider selects the provider for the configured mode.
"""

import hmac
import logging

import httpx
from fastmcp.server.auth import AccessToken, RemoteAuthProvider, TokenVerifier
from fastmcp.server.auth.providers.jwt import JWTVerifier
from pydantic import AnyHttpUrl
from starlette.responses import JSONResponse
from starlette.routing import Route
from urllib.parse import urlparse

from config import McpConfig

logger = logging.getLogger(__name__)

# Scopes advertised in the RFC 9728 protected-resource metadata.
MCP_SCOPES = ["mcp:tools", "mcp:prompts", "mcp:resources"]


class ApiKeyVerifier(TokenVerifier):
    """Verifies the static API key configured via MCP_API_KEY.

    The comparison is constant-time and the key is never logged or echoed in
    responses — callers only ever see a generic 401.
    """

    def __init__(self, api_key: str):
        super().__init__()
        self._api_key = api_key

    async def verify_token(self, token: str) -> AccessToken | None:
        # compare_digest(b"", b"") is True, so an empty configured key plus an
        # empty token would authenticate. Reject empty credentials. (Config
        # validation already forbids a blank MCP_API_KEY; this is defence in depth.)
        if not token or not self._api_key:
            return None
        if hmac.compare_digest(token.encode(), self._api_key.encode()):
            return AccessToken(token=token, client_id="api-key", scopes=MCP_SCOPES)
        return None


def discover_oidc_endpoints(
    realm_url: str,
    *,
    issuer_override: str | None = None,
    timeout: float = 5.0,
) -> dict[str, str]:
    """Resolve the realm's endpoints via OIDC discovery (RFC 8414).

    Endpoint *paths* follow Keycloak's stable conventions and are synthesized
    from ``realm_url`` if discovery fails (e.g. Keycloak still starting). The
    issuer is not: Keycloak stamps ``iss`` from its ``frontendUrl``, which behind
    a reverse proxy differs from ``realm_url``, so it is never guessed from the
    fetch URL. An explicit ``issuer_override`` (KEYCLOAK_ISSUER) wins, else the
    discovered value is used; discovery failure with no override raises rather
    than reject every valid token on an issuer mismatch. JWKS is fetched lazily.
    """
    realm_url = realm_url.rstrip("/")
    discovery_url = f"{realm_url}/.well-known/openid-configuration"
    # Endpoint paths are conventional and safe to synthesize; the issuer is not.
    path_defaults = {
        "jwks_uri": f"{realm_url}/protocol/openid-connect/certs",
        "authorization_endpoint": f"{realm_url}/protocol/openid-connect/auth",
        "token_endpoint": f"{realm_url}/protocol/openid-connect/token",
        # RFC 7591 Dynamic Client Registration. The /register proxy in
        # KeycloakProvider.get_routes forwards to this so DCR-driven clients
        # (Open WebUI, CLI OAuth clients) can register against Keycloak.
        "registration_endpoint": f"{realm_url}/clients-registrations/openid-connect",
    }
    try:
        response = httpx.get(discovery_url, timeout=timeout)
        response.raise_for_status()
        document = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        if not issuer_override:
            raise RuntimeError(
                f"OIDC discovery at {discovery_url} failed ({exc}) and no "
                "KEYCLOAK_ISSUER is configured. Set KEYCLOAK_ISSUER to the "
                "realm's public issuer URL, or make discovery reachable at "
                "startup. (The issuer is not derived from KEYCLOAK_URL: if "
                "Keycloak's frontendUrl differs, every valid token is rejected.)"
            ) from exc
        logger.warning(
            f"OIDC discovery at {discovery_url} failed ({exc}) — falling back to "
            "standard Keycloak endpoint paths; using the configured "
            "KEYCLOAK_ISSUER as the expected token issuer"
        )
        return {"issuer": issuer_override, **path_defaults}

    # get(key, default) substitutes only when the key is absent, so a
    # present-but-empty field is kept as-is rather than masked by a default.
    endpoints = {
        key: document.get(key, default) for key, default in path_defaults.items()
    }
    issuer = issuer_override or document.get("issuer")
    if not issuer:
        raise RuntimeError(
            f"OIDC discovery document at {discovery_url} has no usable 'issuer' "
            "and no KEYCLOAK_ISSUER is configured. Set KEYCLOAK_ISSUER to the "
            "realm's public issuer URL."
        )
    endpoints["issuer"] = issuer
    return endpoints


class KeycloakProvider(RemoteAuthProvider):
    """Validates Keycloak bearer tokens and serves RFC 9728 resource metadata.

    JWTs are validated against the realm's JWKS (signature, expiry, issuer and
    audience). Keys are cached and refetched automatically when an unknown key
    ID appears, so JWKS rotation needs no restart.
    """

    def __init__(
        self,
        *,
        realm_url: str,
        public_url: str,
        audience: str,
        resource_name: str,
        endpoints: dict[str, str],
        token_verifier: TokenVerifier | None = None,
    ):
        self.realm_url = realm_url.rstrip("/")
        self.endpoints = endpoints
        # Expected token claims, exposed so AuthGateMiddleware can scope its
        # expired-token rate-limit exemption to JWTs minted for this resource.
        self.expected_issuer = endpoints["issuer"]
        self.expected_audience = audience
        # Reused by the DCR and AS-metadata proxies to keep connections to
        # Keycloak alive. Lives for the process lifetime; no close hook needed.
        self._proxy_client: httpx.AsyncClient | None = None
        if token_verifier is None:
            token_verifier = JWTVerifier(
                jwks_uri=endpoints["jwks_uri"],
                issuer=endpoints["issuer"],
                algorithm="RS256",
                audience=audience,
            )
        super().__init__(
            token_verifier=token_verifier,
            authorization_servers=[AnyHttpUrl(self.realm_url)],
            base_url=public_url,
            scopes_supported=MCP_SCOPES,
            resource_name=resource_name,
        )

    def _get_proxy_client(self) -> httpx.AsyncClient:
        """Return the shared outbound client, created lazily so it binds to the
        request-serving event loop rather than the one active at construction."""
        if self._proxy_client is None:
            self._proxy_client = httpx.AsyncClient(timeout=10.0)
        return self._proxy_client

    def _register_url(self) -> str:
        """Public URL of this server's /register proxy (RFC 7591 DCR).

        Rooted at base_url — the URL clients use to reach this server — so the
        value advertised in AS metadata is the one the client can actually POST
        to, not an internal/backend address.
        """
        return f"{str(self.base_url).rstrip('/')}/register"

    def get_routes(self, mcp_path: str | None = None) -> list[Route]:
        """Serve OAuth metadata (RFC 9728 + a rewritten RFC 8414 doc) and a DCR proxy.

        Replaces the SDK's default RFC 9728 handler so the protected-resource
        document also carries the realm's authorization and token endpoints
        (extra members are permitted by RFC 9728 §2), and is served at the root
        well-known path in addition to the path-scoped one referenced by 401
        responses.

        Also exposes, so DCR-driven clients (Open WebUI, CLI OAuth clients) can
        bootstrap entirely against this origin:

        - GET /.well-known/oauth-authorization-server — proxies Keycloak's RFC
          8414 AS metadata with registration_endpoint rewritten to this server's
          /register (see _authorization_server_metadata). Clients that fetch AS
          metadata from the resource origin then find a reachable DCR endpoint.
        - POST /register — passthrough to Keycloak's RFC 7591 DCR endpoint (see
          _register_endpoint). Clients derive this URL as {mcp_base}/register
          rather than reading registration_endpoint out of the metadata, so
          without it their registration step 404s and the handshake never
          completes.
        """
        self.set_mcp_path(mcp_path)
        resource_url = self._get_resource_url(mcp_path)
        metadata = {
            "resource": str(resource_url),
            "authorization_servers": [self.realm_url],
            "bearer_methods_supported": ["header"],
            "scopes_supported": MCP_SCOPES,
            "resource_name": self.resource_name,
            "authorization_endpoint": self.endpoints["authorization_endpoint"],
            "token_endpoint": self.endpoints["token_endpoint"],
        }

        async def metadata_endpoint(request) -> JSONResponse:
            # Cross-origin access (incl. the preflight) is handled uniformly by
            # CORSMiddleware in create_http_app, gated by MCP_CORS_ALLOW_ORIGINS;
            # no hand-written wildcard header here.
            return JSONResponse(metadata)

        well_known = "/.well-known/oauth-protected-resource"
        paths = [well_known]
        resource_path = urlparse(str(resource_url)).path.rstrip("/")
        if resource_path:
            # urlparse().path starts with "/" when nonempty, so no separator "/" needed here.
            paths.append(f"{well_known}{resource_path}")
        routes = [
            Route(path, metadata_endpoint, methods=["GET"]) for path in paths
        ]
        routes.append(
            Route(
                "/.well-known/oauth-authorization-server",
                self._authorization_server_metadata,
                methods=["GET"],
            )
        )
        routes.append(
            Route("/register", self._register_endpoint, methods=["POST"])
        )
        return routes

    async def _authorization_server_metadata(self, request) -> JSONResponse:
        """Proxy Keycloak's RFC 8414 AS metadata, rewriting registration_endpoint.

        Fetches the realm's own authorization-server metadata and overrides
        registration_endpoint to this server's /register proxy, so a client that
        reads AS metadata from the resource origin is pointed at a DCR endpoint
        it can reach (Keycloak's real one may be on an internal-only address).
        Other members are relayed unchanged. A fetch failure surfaces as 502.
        """
        upstream_url = f"{self.realm_url}/.well-known/oauth-authorization-server"
        try:
            upstream = await self._get_proxy_client().get(upstream_url)
            upstream.raise_for_status()
            document = upstream.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(f"AS-metadata proxy to {upstream_url} failed: {exc}")
            return JSONResponse(
                {"error": "proxy_error", "error_description": str(exc)},
                status_code=502,
            )
        document["registration_endpoint"] = self._register_url()
        return JSONResponse(document)

    async def _register_endpoint(self, request) -> JSONResponse:
        """Proxy RFC 7591 Dynamic Client Registration to Keycloak.

        Forwards the client's registration request body verbatim to the realm's
        registration endpoint and relays Keycloak's status and JSON response.
        The request carries no MCP credential (a client registering does not yet
        have one), so /register is exempt from the auth gate; Keycloak enforces
        its own client-registration policy. A network/transport failure surfaces
        as HTTP 502 rather than a bare 500.
        """
        endpoint = self.endpoints["registration_endpoint"]
        body = await request.body()
        try:
            upstream = await self._get_proxy_client().post(
                endpoint,
                content=body,
                headers={"Content-Type": "application/json"},
            )
        except httpx.HTTPError as exc:
            logger.warning(f"DCR proxy to {endpoint} failed: {exc}")
            return JSONResponse(
                {
                    "error": "registration_proxy_error",
                    "error_description": str(exc),
                },
                status_code=502,
            )
        # Relay Keycloak's own status (e.g. 201 on success, 401/403 when its
        # client-registration policy rejects the request) and JSON body as-is.
        try:
            data = upstream.json()
        except ValueError:
            data = {"error": "invalid_upstream_response", "body": upstream.text}
        return JSONResponse(data, status_code=upstream.status_code)


class ApiKeyOrKeycloakProvider(KeycloakProvider):
    """MCP_AUTH_MODE=both: accepts the static API key or a Keycloak token.

    Transition/development path — not recommended for production.
    """

    def __init__(self, *, api_key: str, **kwargs):
        super().__init__(**kwargs)
        self._api_key_verifier = ApiKeyVerifier(api_key)

    async def verify_token(self, token: str) -> AccessToken | None:
        return await self._api_key_verifier.verify_token(
            token
        ) or await super().verify_token(token)


def build_auth_provider(config: McpConfig) -> TokenVerifier:
    """Build the auth provider for the configured MCP_AUTH_MODE."""
    if config.mcp_auth_mode == "apikey":
        return ApiKeyVerifier(config.mcp_api_key.get_secret_value())

    realm_url = f"{config.keycloak_url.rstrip('/')}/realms/{config.keycloak_realm}"
    keycloak_kwargs = {
        "realm_url": realm_url,
        "public_url": config.mcp_public_url,
        "audience": config.keycloak_audience or config.keycloak_client_id,
        "resource_name": config.mcp_server_name,
        "endpoints": discover_oidc_endpoints(
            realm_url,
            issuer_override=config.keycloak_issuer,
            timeout=config.oidc_discovery_timeout_seconds,
        ),
    }
    if config.mcp_auth_mode == "keycloak":
        return KeycloakProvider(**keycloak_kwargs)
    return ApiKeyOrKeycloakProvider(
        api_key=config.mcp_api_key.get_secret_value(), **keycloak_kwargs
    )
