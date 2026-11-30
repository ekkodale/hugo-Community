"""
Configuration module for the Hugo MCP Server.

All parameters are loaded from environment variables via Pydantic BaseSettings.
Configure which tools to enable via MCP_TOOLS and provide the required
credentials for each enabled tool.
"""

from importlib.metadata import PackageNotFoundError, version
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings


def _package_version() -> str:
    """Return the installed hugo-mcp package version, or a fallback if not found.

    The package metadata is the single source of truth for the version (set in
    pyproject.toml). When running from an uninstalled source checkout the metadata
    may be absent, so fall back to a sentinel rather than crash at startup.
    """
    try:
        return version("hugo-mcp")
    except PackageNotFoundError:
        return "0.0.0+unknown"


class McpConfig(BaseSettings):
    """Configuration for the Hugo MCP Server loaded from environment variables."""

    # ── Server ────────────────────────────────────────────────────────────────

    mcp_server_name: str = Field(
        default="hugo",
        description="Display name of the MCP server (shown in clients)",
        alias="MCP_SERVER_NAME",
    )
    mcp_server_version: str = Field(
        default_factory=_package_version,
        description=(
            "Server version reported in the MCP initialize response. "
            "Defaults to the installed package version; override only if needed."
        ),
        alias="MCP_SERVER_VERSION",
    )
    mcp_server_host: str = Field(
        default="0.0.0.0",
        description="Host to bind when using HTTP transport",
        alias="MCP_SERVER_HOST",
    )
    mcp_server_port: int = Field(
        default=8090,
        description="Port to bind when using HTTP transport",
        alias="MCP_SERVER_PORT",
    )
    mcp_transport: str = Field(
        default="streamable-http",
        description="Transport protocol: 'streamable-http' (Docker/network, used by Open WebUI) or 'stdio' (local subprocess)",
        alias="MCP_TRANSPORT",
    )

    # ── Authentication (HTTP transport only) ──────────────────────────────────

    mcp_auth_mode: Literal["apikey", "keycloak", "both"] = Field(
        default="apikey",
        description=(
            "Authentication mode for the MCP endpoint: 'apikey' (static key), "
            "'keycloak' (OAuth 2.1 bearer tokens), or 'both' "
            "(transition/development only — not for production)."
        ),
        alias="MCP_AUTH_MODE",
    )
    mcp_api_key: SecretStr | None = Field(
        default=None,
        description=(
            "Static API key required for MCP_AUTH_MODE=apikey|both. "
            "Never written to logs or responses."
        ),
        alias="MCP_API_KEY",
    )
    mcp_public_url: str = Field(
        default="http://localhost:8090",
        description=(
            "Public URL clients use to reach this server. TLS (https://) is "
            "required; plain http:// is only allowed for localhost. When TLS "
            "terminates at a reverse proxy, set this to the proxy's URL."
        ),
        alias="MCP_PUBLIC_URL",
    )
    mcp_cors_allow_origins: list[str] = Field(
        default_factory=list,
        description=(
            "Exact web origins (scheme+host+port) allowed to make browser "
            "(cross-origin) requests, e.g. [\"https://chat.example.com\"]. Empty "
            "(default) disables cross-origin browser access; server-side clients "
            "are unaffected. Matched exactly — never use '*'."
        ),
        alias="MCP_CORS_ALLOW_ORIGINS",
    )
    mcp_trust_proxy_headers: bool = Field(
        default=False,
        description=(
            "Trust X-Forwarded-For to identify the client for rate limiting. "
            "Enable ONLY behind a trusted proxy that sets/appends it (the "
            "right-most entry is used, which clients cannot forge). When off "
            "(default), the socket peer is used — behind a proxy that means all "
            "clients share one bucket (the proxy's IP)."
        ),
        alias="MCP_TRUST_PROXY_HEADERS",
    )
    keycloak_url: str | None = Field(
        default=None,
        description="Base URL of the Keycloak instance, e.g. 'https://id.example.com'",
        alias="KEYCLOAK_URL",
    )
    keycloak_realm: str | None = Field(
        default=None,
        description="Keycloak realm that issues tokens for this server",
        alias="KEYCLOAK_REALM",
    )
    keycloak_client_id: str | None = Field(
        default=None,
        description="Client ID this server is registered as in Keycloak",
        alias="KEYCLOAK_CLIENT_ID",
    )
    keycloak_audience: str | None = Field(
        default=None,
        description=(
            "Expected 'aud' claim in incoming tokens. "
            "Defaults to KEYCLOAK_CLIENT_ID."
        ),
        alias="KEYCLOAK_AUDIENCE",
    )
    keycloak_issuer: str | None = Field(
        default=None,
        description=(
            "Expected 'iss' claim — the realm's public issuer URL as Keycloak "
            "stamps it (from frontendUrl), which behind a reverse proxy may "
            "differ from KEYCLOAK_URL. When unset, the value from OIDC discovery "
            "is used; set it explicitly when discovery may be unavailable at "
            "startup or the proxy rewrites the issuer."
        ),
        alias="KEYCLOAK_ISSUER",
    )
    oidc_discovery_timeout_seconds: float = Field(
        default=5.0,
        gt=0,
        description=(
            "Timeout (seconds) for the one-shot OIDC discovery request at "
            "startup. On timeout the server falls back to Keycloak's standard "
            "endpoint paths; the expected issuer then comes from KEYCLOAK_ISSUER "
            "(discovery failure with no KEYCLOAK_ISSUER set is a startup error)."
        ),
        alias="OIDC_DISCOVERY_TIMEOUT_SECONDS",
    )

    # ── Rate limiting (failed-auth brute-force protection) ─────────────────────

    rate_limit_max_failures: int = Field(
        default=10,
        ge=1,
        description=(
            "Number of failed auth attempts within the window before a client IP "
            "is blocked."
        ),
        alias="MCP_RATE_LIMIT_MAX_FAILURES",
    )
    rate_limit_window_seconds: float = Field(
        default=60.0,
        gt=0,
        description=(
            "Sliding window (seconds) over which failed auth attempts are "
            "counted."
        ),
        alias="MCP_RATE_LIMIT_WINDOW_SECONDS",
    )
    rate_limit_block_seconds: float = Field(
        default=300.0,
        gt=0,
        description=(
            "How long (seconds) a client IP stays blocked once the failure "
            "threshold is reached."
        ),
        alias="MCP_RATE_LIMIT_BLOCK_SECONDS",
    )
    register_rate_limit_max_requests: int = Field(
        default=20,
        ge=1,
        description=(
            "Max Dynamic Client Registration requests to /register per client IP "
            "within the window. /register is unauthenticated by design (RFC 7591 "
            "bootstrap), so this caps registration-flood DoS on the OAuth "
            "handshake independently of the failed-auth limiter."
        ),
        alias="MCP_REGISTER_RATE_LIMIT_MAX_REQUESTS",
    )
    register_rate_limit_window_seconds: float = Field(
        default=60.0,
        gt=0,
        description=(
            "Sliding window (seconds) over which /register requests are counted."
        ),
        alias="MCP_REGISTER_RATE_LIMIT_WINDOW_SECONDS",
    )

    # ── Tools ─────────────────────────────────────────────────────────────────

    mcp_tools: list[str] = Field(
        default_factory=list,
        description=(
            "List of tools to enable. "
            "Available: ['search_knowledge']. "
            "Example: [\"search_knowledge\"]"
        ),
        alias="MCP_TOOLS",
    )
    search_knowledge_description: str | None = Field(
        default=None,
        description=(
            "Override the description (the text shown to the LLM) of the "
            "search_knowledge tool. Use this to steer how and when the model "
            "calls the tool — e.g. query-formulation rules, multi-step recall, "
            "answer contract — without a code change. When unset or blank, the "
            "built-in default description in tools/search_knowledge.py is used."
        ),
        alias="SEARCH_KNOWLEDGE_DESCRIPTION",
    )

    @field_validator("keycloak_issuer", mode="before")
    @classmethod
    def _blank_issuer_is_none(cls, v: object) -> object:
        """Treat an empty/whitespace string as "unset" for the optional issuer.

        Docker Compose substitutes `${KEYCLOAK_ISSUER:-}` to an empty string when
        the variable is not set; coerce it to None so an unset issuer falls back
        to the discovered value rather than being treated as a configured one.
        """
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("search_knowledge_description", mode="before")
    @classmethod
    def _blank_description_is_none(cls, v: object) -> object:
        """Treat an empty/whitespace string as "unset" for the description override.

        Docker Compose substitutes `${SEARCH_KNOWLEDGE_DESCRIPTION:-}` to an empty
        string when the variable is not set. An empty description would hide the
        tool's purpose from the LLM, so fall back to the built-in default instead.
        """
        if isinstance(v, str) and not v.strip():
            return None
        return v

    # ── LiteLLM (required for search_knowledge) ───────────────────────────────

    litellm_base_url: str | None = Field(
        default=None,
        description="Base URL for LiteLLM service, e.g. 'http://local-litellm:4000/v1'",
        alias="LITELLM_BASE_URL",
    )
    litellm_api_key: str | None = Field(
        default=None,
        description="API key for LiteLLM service",
        alias="LITELLM_API_KEY",
    )
    embedding_model: str = Field(
        default="text-embedding-3-large",
        description="Embedding model name supported by your LiteLLM instance",
        alias="EMBEDDING_MODEL",
    )
    litellm_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        description="Timeout (seconds) for embedding requests to LiteLLM",
        alias="LITELLM_TIMEOUT_SECONDS",
    )

    # ── Qdrant (required for search_knowledge) ────────────────────────────────

    qdrant_url: str | None = Field(
        default=None,
        description="URL for Qdrant vector database, e.g. 'http://local-qdrant:6333'",
        alias="QDRANT_URL",
    )
    qdrant_api_key: str | None = Field(
        default=None,
        description="API key for Qdrant (leave empty if no auth configured)",
        alias="QDRANT_API_KEY",
    )
    qdrant_collection_name: str | None = Field(
        default=None,
        description="Qdrant collection to search in",
        alias="QDRANT_COLLECTION_NAME",
    )
    qdrant_results_limit: int = Field(
        default=10,
        ge=1,
        description="Maximum number of results returned per search (minimum 1)",
        alias="QDRANT_RESULTS_LIMIT",
    )
    qdrant_score_threshold: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Minimum similarity score (0-1). Results below this are filtered out.",
        alias="QDRANT_SCORE_THRESHOLD",
    )

    @field_validator("qdrant_score_threshold", mode="before")
    @classmethod
    def _empty_str_is_none(cls, v: object) -> object:
        """Treat an empty/whitespace string as "unset" for the optional threshold.

        Docker Compose substitutes `${QDRANT_SCORE_THRESHOLD:-}` to an empty
        string when the variable is not set, which Pydantic would otherwise
        reject as an invalid float — crashing the server at startup. Coerce it
        to None so an unset threshold behaves the same as omitting the variable.
        """
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("qdrant_results_limit", mode="before")
    @classmethod
    def _empty_str_is_default_limit(cls, v: object) -> object:
        """Treat an empty/whitespace string as "unset" for the results limit.

        Like the threshold above, Docker Compose substitutes
        `${QDRANT_RESULTS_LIMIT:-}` to an empty string when unset, which Pydantic
        would reject as an invalid int. The limit has no "unlimited" mode
        (`ge=1`), so fall back to the declared default rather than crashing.
        """
        if isinstance(v, str) and not v.strip():
            return cls.model_fields["qdrant_results_limit"].default
        return v

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "populate_by_name": True,
        "extra": "ignore",
    }

    @model_validator(mode="after")
    def _validate_auth_settings(self) -> "McpConfig":
        """Fail fast at startup when the auth mode lacks its required settings.

        Auth applies to the HTTP transport only — stdio runs as a local
        subprocess of the client and has no network endpoint to protect.
        """
        if self.mcp_transport != "streamable-http":
            return self
        if self.mcp_auth_mode in ("apikey", "both") and not (
            self.mcp_api_key and self.mcp_api_key.get_secret_value().strip()
        ):
            # Reject a blank key, not just an unset one: Docker Compose
            # substitutes `${MCP_API_KEY:-}` to an empty string when unset, which
            # Pydantic accepts as SecretStr(""). Allowing it would enable an
            # empty-Bearer auth bypass (see ApiKeyVerifier.verify_token).
            raise ValueError(
                f"MCP_AUTH_MODE={self.mcp_auth_mode} requires MCP_API_KEY to be "
                "set and non-empty"
            )
        if self.mcp_auth_mode in ("keycloak", "both"):
            missing = [
                name
                for name, value in (
                    ("KEYCLOAK_URL", self.keycloak_url),
                    ("KEYCLOAK_REALM", self.keycloak_realm),
                    ("KEYCLOAK_CLIENT_ID", self.keycloak_client_id),
                )
                if not value
            ]
            if missing:
                raise ValueError(
                    f"MCP_AUTH_MODE={self.mcp_auth_mode} requires "
                    f"{', '.join(missing)} to be set"
                )
        return self
