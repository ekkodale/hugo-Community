"""
Tests for the authentication layer.

Covers the acceptance criteria:
- MCP endpoint rejects missing/wrong credentials with HTTP 401
- the API key is never written to logs
- failed attempts are logged and rate-limited (10/min -> 5 min block, HTTP 429)
- Keycloak JWTs: expired, badly signed, or wrong-audience tokens are rejected
- 401 responses carry a WWW-Authenticate header pointing at the resource metadata
- /.well-known/oauth-protected-resource serves RFC 9728 metadata with scopes
  and the realm's token endpoint
- TLS policy: https ok, http only for localhost (with warning), otherwise refuse
- /health stays reachable without authentication
"""

import base64
import json
import logging
import time

import httpx
import pytest
from authlib.jose import JsonWebKey
from authlib.jose import jwt as jose_jwt
from fastmcp.server.auth.providers.jwt import JWTVerifier
from pydantic import ValidationError

import auth.verification as verification_module
from auth import (
    MCP_SCOPES,
    ApiKeyOrKeycloakProvider,
    ApiKeyVerifier,
    AuthGateMiddleware,
    KeycloakProvider,
    RateLimiter,
    RequestRateLimiter,
    _is_expired_jwt,
    check_transport_security,
    discover_oidc_endpoints,
)
from config import McpConfig
from server import create_http_app

API_KEY = "test-api-key-123"
REALM_URL = "http://keycloak.local/realms/hugo"
ENDPOINTS = {
    "issuer": REALM_URL,
    "jwks_uri": f"{REALM_URL}/protocol/openid-connect/certs",
    "authorization_endpoint": f"{REALM_URL}/protocol/openid-connect/auth",
    "token_endpoint": f"{REALM_URL}/protocol/openid-connect/token",
    "registration_endpoint": f"{REALM_URL}/clients-registrations/openid-connect",
}
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0.0.0"},
    },
}
MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


def make_config(**overrides) -> McpConfig:
    settings = {"MCP_API_KEY": API_KEY, "MCP_TOOLS": ["categorize_building"]}
    settings.update(overrides)
    return McpConfig(_env_file=None, **settings)


def make_client(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    )


# ── Configuration validation ──────────────────────────────────────────────────


def test_apikey_mode_requires_key():
    with pytest.raises(ValidationError, match="MCP_API_KEY"):
        McpConfig(_env_file=None)


def test_apikey_mode_rejects_blank_key():
    # Docker Compose substitutes `${MCP_API_KEY:-}` to an empty string when
    # unset; a blank key must be rejected, not just an absent one — otherwise
    # an empty Bearer token would authenticate (compare_digest(b"", b"")).
    with pytest.raises(ValidationError, match="MCP_API_KEY"):
        McpConfig(_env_file=None, MCP_API_KEY="")
    with pytest.raises(ValidationError, match="MCP_API_KEY"):
        McpConfig(_env_file=None, MCP_API_KEY="   ")


def test_keycloak_mode_requires_keycloak_settings():
    with pytest.raises(ValidationError, match="KEYCLOAK_URL"):
        McpConfig(_env_file=None, MCP_AUTH_MODE="keycloak")


def test_stdio_transport_needs_no_auth_settings():
    config = McpConfig(_env_file=None, MCP_TRANSPORT="stdio")
    assert config.mcp_api_key is None


def test_api_key_not_exposed_in_repr():
    config = make_config()
    assert API_KEY not in repr(config)
    assert API_KEY not in str(config)


# ── API key verifier (empty-credential guard) ────────────────────────────────


async def test_api_key_verifier_rejects_empty_token():
    # An empty Bearer token must never authenticate, even against a real key.
    verifier = ApiKeyVerifier(API_KEY)
    assert await verifier.verify_token("") is None
    assert await verifier.verify_token(API_KEY) is not None


async def test_api_key_verifier_with_empty_key_rejects_everything():
    # Defence in depth: even if constructed with an empty key, the verifier must
    # not accept an empty token (compare_digest(b"", b"") would be True).
    verifier = ApiKeyVerifier("")
    assert await verifier.verify_token("") is None
    assert await verifier.verify_token("anything") is None


# ── API key mode (HTTP) ───────────────────────────────────────────────────────


async def test_mcp_endpoint_without_credentials_returns_401():
    app = create_http_app(make_config())
    async with make_client(app) as client:
        response = await client.post("/mcp", json=INITIALIZE, headers=MCP_HEADERS)
    assert response.status_code == 401
    assert "www-authenticate" in response.headers


async def test_wrong_key_returns_401_and_key_never_logged(caplog):
    caplog.set_level(logging.INFO)
    app = create_http_app(make_config())
    async with make_client(app) as client:
        response = await client.post(
            "/mcp",
            json=INITIALIZE,
            headers={**MCP_HEADERS, "Authorization": "Bearer totally-wrong-key"},
        )
    assert response.status_code == 401
    assert "Authentication failed" in caplog.text
    assert "totally-wrong-key" not in caplog.text
    assert API_KEY not in caplog.text
    assert API_KEY not in response.text


async def test_valid_api_key_reaches_mcp_endpoint():
    app = create_http_app(make_config())
    inner = app.app
    async with inner.router.lifespan_context(inner), make_client(app) as client:
        response = await client.post(
            "/mcp",
            json=INITIALIZE,
            headers={**MCP_HEADERS, "Authorization": f"Bearer {API_KEY}"},
        )
    assert response.status_code == 200


async def test_x_api_key_header_is_accepted():
    app = create_http_app(make_config())
    inner = app.app
    async with inner.router.lifespan_context(inner), make_client(app) as client:
        response = await client.post(
            "/mcp",
            json=INITIALIZE,
            headers={**MCP_HEADERS, "X-API-Key": API_KEY},
        )
    assert response.status_code == 200


async def test_health_needs_no_authentication():
    app = create_http_app(make_config())
    async with make_client(app) as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


# ── Rate limiting ─────────────────────────────────────────────────────────────


def test_rate_limiter_blocks_after_max_failures():
    limiter = RateLimiter(max_failures=3, window_seconds=60, block_seconds=300)
    for _ in range(3):
        limiter.record_failure("1.2.3.4")
    assert limiter.retry_after("1.2.3.4") is not None
    assert limiter.retry_after("1.2.3.4") <= 300
    assert limiter.retry_after("5.6.7.8") is None


def test_rate_limiter_ignores_failures_outside_window():
    limiter = RateLimiter(max_failures=3, window_seconds=0.01, block_seconds=300)
    limiter.record_failure("1.2.3.4")
    limiter.record_failure("1.2.3.4")
    time.sleep(0.02)
    limiter.record_failure("1.2.3.4")
    assert limiter.retry_after("1.2.3.4") is None


async def test_ten_failures_per_minute_trigger_429():
    # Requests carry a (wrong) credential — genuine failed attempts, which is
    # what the rate limiter counts.
    bad_auth = {**MCP_HEADERS, "Authorization": "Bearer wrong-key"}
    app = create_http_app(make_config())
    async with make_client(app) as client:
        for _ in range(10):
            response = await client.post("/mcp", json=INITIALIZE, headers=bad_auth)
            assert response.status_code == 401
        response = await client.post("/mcp", json=INITIALIZE, headers=bad_auth)
    assert response.status_code == 429
    assert "retry-after" in response.headers


async def test_credentialless_401s_do_not_trigger_rate_limit():
    # The first request of the OAuth discovery flow is intentionally
    # credential-less; the 401 + WWW-Authenticate tells the client where to
    # authenticate. Those must not count toward the block, or conformant
    # clients would be locked out during bootstrap.
    app = create_http_app(make_config())
    async with make_client(app) as client:
        for _ in range(15):
            response = await client.post("/mcp", json=INITIALIZE, headers=MCP_HEADERS)
            assert response.status_code == 401


# ── CORS / browser preflight ──────────────────────────────────────────────────


async def test_no_cors_headers_when_origins_unset():
    # Closed by default: with no MCP_CORS_ALLOW_ORIGINS the middleware is not
    # mounted, so a cross-origin GET gets no Access-Control-Allow-Origin and a
    # preflight is not specially handled. Server-side clients are unaffected.
    app = create_http_app(make_config())
    async with make_client(app) as client:
        response = await client.get(
            "/.well-known/oauth-protected-resource",
            headers={"Origin": "https://chat.example.com"},
        )
    assert "access-control-allow-origin" not in response.headers


async def test_cors_preflight_allowed_for_configured_origin():
    # OPTIONS preflight from an allowed origin is answered by CORSMiddleware
    # (not Starlette's default 405), so the browser proceeds to the real GET.
    app = create_http_app(
        make_config(MCP_CORS_ALLOW_ORIGINS=["https://chat.example.com"])
    )
    async with make_client(app) as client:
        response = await client.options(
            "/.well-known/oauth-protected-resource",
            headers={
                "Origin": "https://chat.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "https://chat.example.com"
    )


async def test_cors_exposes_session_id_header():
    # The server returns the MCP session id in the Mcp-Session-Id response
    # header; a browser client can't read it (and so can't continue the session)
    # unless it is on Access-Control-Expose-Headers.
    app = create_http_app(
        make_config(MCP_CORS_ALLOW_ORIGINS=["https://chat.example.com"])
    )
    async with make_client(app) as client:
        response = await client.get(
            "/.well-known/oauth-protected-resource",
            headers={"Origin": "https://chat.example.com"},
        )
    exposed = response.headers.get("access-control-expose-headers", "")
    assert "mcp-session-id" in exposed.lower()


async def test_cors_rejects_unlisted_origin():
    # An origin not on the allowlist gets no allow-origin header, so the browser
    # blocks the cross-origin read. Exact match — a different origin is denied.
    app = create_http_app(
        make_config(MCP_CORS_ALLOW_ORIGINS=["https://chat.example.com"])
    )
    async with make_client(app) as client:
        response = await client.options(
            "/.well-known/oauth-protected-resource",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert "access-control-allow-origin" not in response.headers


def _scope(*, peer: str, forwarded: str | None = None) -> dict:
    headers = [(b"host", b"testserver")]
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode()))
    return {"type": "http", "client": (peer, 12345), "headers": headers}


def make_gate(*, trust_proxy_headers: bool) -> AuthGateMiddleware:
    return AuthGateMiddleware(
        app=None,
        accept_api_key_header=True,
        trust_proxy_headers=trust_proxy_headers,
    )


def test_client_ip_uses_socket_peer_by_default():
    gate = make_gate(trust_proxy_headers=False)
    # X-Forwarded-For is ignored when proxy headers are not trusted — otherwise
    # any client could spoof it to dodge or misattribute the rate limit.
    assert gate._client_ip(_scope(peer="10.0.0.1", forwarded="1.2.3.4")) == "10.0.0.1"


def test_client_ip_uses_rightmost_forwarded_for_when_trusted():
    gate = make_gate(trust_proxy_headers=True)
    # The right-most entry is the address the trusted proxy appended; the
    # left-most ones are client-supplied and spoofable.
    scope = _scope(peer="10.0.0.1", forwarded="1.2.3.4, 203.0.113.7")
    assert gate._client_ip(scope) == "203.0.113.7"


def test_client_ip_ignores_spoofed_forwarded_for_prefix():
    # An attacker prepends a unique forged entry per request to mint fresh
    # rate-limit buckets. With the right-most (proxy-appended) entry as the key,
    # every request still maps to the same real client IP.
    gate = make_gate(trust_proxy_headers=True)
    bucket1 = gate._client_ip(_scope(peer="10.0.0.1", forwarded="9.9.9.1, 203.0.113.7"))
    bucket2 = gate._client_ip(_scope(peer="10.0.0.1", forwarded="9.9.9.2, 203.0.113.7"))
    assert bucket1 == bucket2 == "203.0.113.7"


def test_client_ip_falls_back_to_peer_for_non_ip_forwarded_value():
    # A forged free-text X-Forwarded-For must not become a bucket key.
    gate = make_gate(trust_proxy_headers=True)
    assert gate._client_ip(_scope(peer="10.0.0.1", forwarded="not-an-ip")) == "10.0.0.1"


def test_client_ip_falls_back_to_peer_without_forwarded_header():
    gate = make_gate(trust_proxy_headers=True)
    assert gate._client_ip(_scope(peer="10.0.0.1")) == "10.0.0.1"


# ── AuthGateMiddleware (ASGI integration, driven directly over a stub app) ────


class _RecordingApp:
    """Stub ASGI inner app: records the scope it saw and returns a fixed status."""

    def __init__(self, status: int = 200):
        self.status = status
        self.seen_scope: dict | None = None

    async def __call__(self, scope, receive, send) -> None:
        self.seen_scope = scope
        await send({"type": "http.response.start", "status": self.status, "headers": []})
        await send({"type": "http.response.body", "body": b""})


def _http_scope(*, path: str = "/mcp", peer: str = "10.0.0.1", headers=None) -> dict:
    return {
        "type": "http",
        "path": path,
        "client": (peer, 12345),
        "headers": headers or [],
    }


async def _drive(gate, scope) -> dict:
    """Run one request through the gate; return {status, headers}."""
    sent: dict = {}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        if message["type"] == "http.response.start":
            sent["status"] = message["status"]
            sent["headers"] = {k.decode(): v.decode() for k, v in message["headers"]}

    await gate(scope, receive, send)
    return sent


async def test_gate_rewrites_x_api_key_to_authorization_header():
    # X-API-Key must reach the inner app rewritten as a Bearer Authorization
    # header — the header FastMCP's auth layer reads.
    inner = _RecordingApp(status=200)
    gate = AuthGateMiddleware(inner, accept_api_key_header=True)
    scope = _http_scope(headers=[(b"x-api-key", b"secret-key")])
    await _drive(gate, scope)
    forwarded = dict(inner.seen_scope["headers"])
    assert forwarded[b"authorization"] == b"Bearer secret-key"


async def test_gate_does_not_rewrite_when_authorization_already_present():
    # An existing Authorization header wins; X-API-Key is not appended over it.
    inner = _RecordingApp(status=200)
    gate = AuthGateMiddleware(inner, accept_api_key_header=True)
    scope = _http_scope(
        headers=[(b"authorization", b"Bearer real"), (b"x-api-key", b"other")]
    )
    await _drive(gate, scope)
    auth_values = [v for k, v in inner.seen_scope["headers"] if k == b"authorization"]
    assert auth_values == [b"Bearer real"]


async def test_gate_short_circuits_blocked_client_with_429_and_retry_after():
    # A blocked IP is rejected with 429 + Retry-After before reaching the app.
    limiter = RateLimiter(max_failures=1, window_seconds=60, block_seconds=300)
    limiter.record_failure("10.0.0.1")
    inner = _RecordingApp(status=200)
    gate = AuthGateMiddleware(inner, accept_api_key_header=True, rate_limiter=limiter)
    sent = await _drive(gate, _http_scope(peer="10.0.0.1"))
    assert sent["status"] == 429
    assert int(sent["headers"]["retry-after"]) > 0
    assert inner.seen_scope is None  # never forwarded


async def test_gate_counts_401_only_when_credential_present():
    # A 401 carrying a credential feeds the rate limiter; a credential-less one
    # (the OAuth-bootstrap first step) does not.
    limiter = RateLimiter(max_failures=1, window_seconds=60, block_seconds=300)
    gate = AuthGateMiddleware(
        _RecordingApp(status=401), accept_api_key_header=True, rate_limiter=limiter
    )
    await _drive(gate, _http_scope(headers=[]))
    assert limiter.retry_after("10.0.0.1") is None  # not counted

    await _drive(gate, _http_scope(headers=[(b"authorization", b"Bearer wrong")]))
    assert limiter.retry_after("10.0.0.1") is not None  # counted, now blocked


async def test_gate_passes_exempt_paths_through_without_rate_limiting():
    # /health, /.well-known/*, /register bypass the gate entirely.
    for path in ("/health", "/.well-known/oauth-protected-resource", "/register"):
        inner = _RecordingApp(status=200)
        gate = AuthGateMiddleware(inner, accept_api_key_header=True)
        sent = await _drive(gate, _http_scope(path=path))
        assert sent["status"] == 200
        assert inner.seen_scope is not None


async def test_gate_exempts_exact_paths_not_prefix_lookalikes():
    # Exact endpoints match the path exactly or a trailing-slash subpath, not a
    # prefix: /registeree and /healthz go through the auth gate (401 counts).
    for path in ("/registeree", "/healthz", "/register-foo"):
        limiter = RateLimiter(max_failures=1, window_seconds=60, block_seconds=300)
        gate = AuthGateMiddleware(
            _RecordingApp(status=401),
            accept_api_key_header=True,
            rate_limiter=limiter,
        )
        await _drive(
            gate,
            _http_scope(path=path, headers=[(b"authorization", b"Bearer wrong")]),
        )
        assert limiter.retry_after("10.0.0.1") is not None, path  # gated, counted


def test_rate_limiter_drops_empty_failure_buckets_after_block():
    # Blocking a client must not leave an empty per-IP deque behind (memory leak).
    limiter = RateLimiter(max_failures=2, window_seconds=60, block_seconds=300)
    limiter.record_failure("1.2.3.4")
    limiter.record_failure("1.2.3.4")
    assert "1.2.3.4" not in limiter._failures
    assert limiter.retry_after("1.2.3.4") is not None


def test_request_rate_limiter_allows_up_to_cap_then_rejects():
    limiter = RequestRateLimiter(max_requests=3, window_seconds=60)
    assert limiter.check("1.2.3.4") is None
    assert limiter.check("1.2.3.4") is None
    assert limiter.check("1.2.3.4") is None
    retry = limiter.check("1.2.3.4")  # 4th within the window
    assert retry is not None and retry > 0


def test_request_rate_limiter_is_per_client():
    limiter = RequestRateLimiter(max_requests=1, window_seconds=60)
    assert limiter.check("1.1.1.1") is None
    assert limiter.check("1.1.1.1") is not None  # this client is over
    assert limiter.check("2.2.2.2") is None  # a different client is unaffected


def test_request_rate_limiter_frees_slots_as_window_passes():
    limiter = RequestRateLimiter(max_requests=1, window_seconds=0.01)
    assert limiter.check("1.2.3.4") is None
    assert limiter.check("1.2.3.4") is not None  # immediately over
    time.sleep(0.02)
    assert limiter.check("1.2.3.4") is None  # earlier request aged out


async def test_gate_rate_limits_register_requests():
    # /register bypasses the auth gate but not its own request cap: a flood is
    # rejected with 429 + Retry-After once the per-IP cap is exceeded.
    register_limiter = RequestRateLimiter(max_requests=2, window_seconds=60)
    inner = _RecordingApp(status=201)
    gate = AuthGateMiddleware(
        inner, accept_api_key_header=True, register_limiter=register_limiter
    )
    scope_kwargs = {"path": "/register", "peer": "10.0.0.9"}
    assert (await _drive(gate, _http_scope(**scope_kwargs)))["status"] == 201
    assert (await _drive(gate, _http_scope(**scope_kwargs)))["status"] == 201
    blocked = await _drive(gate, _http_scope(**scope_kwargs))
    assert blocked["status"] == 429
    assert int(blocked["headers"]["retry-after"]) > 0


async def test_gate_does_not_rate_limit_register_without_limiter():
    # No register_limiter configured → /register passes through unthrottled.
    inner = _RecordingApp(status=201)
    gate = AuthGateMiddleware(inner, accept_api_key_header=True)
    for _ in range(5):
        sent = await _drive(gate, _http_scope(path="/register"))
        assert sent["status"] == 201


def _gate_with_expected_claims(status: int, limiter: RateLimiter) -> AuthGateMiddleware:
    # Gate scoped to this resource's issuer/audience, as create_http_app wires it.
    return AuthGateMiddleware(
        _RecordingApp(status=status),
        accept_api_key_header=True,
        rate_limiter=limiter,
        expected_issuer=REALM_URL,
        expected_audience="hugo-mcp",
    )


async def test_gate_does_not_count_expired_jwt_401(rsa_key):
    # A 401 from an expired (but well-formed, this-resource) JWT is a client
    # mid-refresh, not an attack — it must not feed the rate limiter, or SDK
    # retry loops lock out.
    limiter = RateLimiter(max_failures=1, window_seconds=60, block_seconds=300)
    gate = _gate_with_expected_claims(401, limiter)
    expired = make_token(rsa_key, expires_in=-60)
    for _ in range(5):
        await _drive(
            gate,
            _http_scope(headers=[(b"authorization", f"Bearer {expired}".encode())]),
        )
    assert limiter.retry_after("10.0.0.1") is None  # never counted


async def test_gate_counts_expired_jwt_for_foreign_issuer_or_audience(rsa_key):
    # The exemption is scoped: an expired token whose iss/aud don't match this
    # resource is not a legitimate client of ours and must still count.
    limiter = RateLimiter(max_failures=10, window_seconds=60, block_seconds=300)
    gate = _gate_with_expected_claims(401, limiter)
    foreign = make_token(rsa_key, issuer="http://evil.example/realms/x", expires_in=-60)
    wrong_aud = make_token(rsa_key, audience="someone-else", expires_in=-60)
    await _drive(gate, _http_scope(headers=[(b"authorization", b"Bearer " + foreign.encode())]))
    await _drive(gate, _http_scope(headers=[(b"authorization", b"Bearer " + wrong_aud.encode())]))
    # Two counted failures recorded (threshold not yet hit).
    assert len(limiter._failures["10.0.0.1"]) == 2


def test_is_expired_jwt_classifies_tokens():
    # exp in the past → expired; future exp, non-JWT, and opaque keys → not.
    now = int(time.time())

    def jwt_with_claims(**claims):
        header = base64.urlsafe_b64encode(b'{"alg":"RS256"}').rstrip(b"=")
        payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=")
        return f"{header.decode()}.{payload.decode()}.sig"

    assert _is_expired_jwt(jwt_with_claims(exp=now - 60)) is True
    assert _is_expired_jwt(jwt_with_claims(exp=now + 60)) is False
    assert _is_expired_jwt("not-a-jwt") is False  # opaque API key
    assert _is_expired_jwt("a.b.c") is False  # three parts, undecodable payload

    # With expected claims, only a matching iss/aud is exempt.
    tok = jwt_with_claims(exp=now - 60, iss=REALM_URL, aud="hugo-mcp")
    assert _is_expired_jwt(tok, expected_issuer=REALM_URL, expected_audience="hugo-mcp") is True
    assert _is_expired_jwt(tok, expected_issuer="http://other") is False
    assert _is_expired_jwt(tok, expected_audience="other") is False
    # aud as a list (RFC 7519) matches when the expected value is a member.
    multi = jwt_with_claims(exp=now - 60, aud=["a", "hugo-mcp"])
    assert _is_expired_jwt(multi, expected_audience="hugo-mcp") is True

    # exp: true must not read as a timestamp (bool is an int subclass).
    assert _is_expired_jwt(jwt_with_claims(exp=True)) is False
    # Oversized value is not decoded/exempted (amplification guard) — it counts.
    assert _is_expired_jwt("x" * 9000 + ".y.z") is False


# ── Keycloak mode (JWT validation) ────────────────────────────────────────────


@pytest.fixture(scope="module")
def rsa_key():
    return JsonWebKey.generate_key("RSA", 2048, is_private=True)


def make_token(key, *, issuer=REALM_URL, audience="hugo-mcp", expires_in=3600) -> str:
    now = int(time.time())
    payload = {
        "iss": issuer,
        "aud": audience,
        "sub": "user-1",
        "azp": "hugo-mcp-cli",
        "iat": now - 10,
        "exp": now + expires_in,
        "scope": "openid profile",
    }
    return jose_jwt.encode({"alg": "RS256", "kid": "test-key"}, payload, key).decode()


def make_keycloak_provider(key) -> KeycloakProvider:
    verifier = JWTVerifier(
        public_key=key.as_pem(is_private=False).decode(),
        issuer=REALM_URL,
        audience="hugo-mcp",
        algorithm="RS256",
    )
    return KeycloakProvider(
        realm_url=REALM_URL,
        public_url="https://mcp.example.com",
        audience="hugo-mcp",
        resource_name="hugo",
        endpoints=ENDPOINTS,
        token_verifier=verifier,
    )


async def test_valid_token_is_accepted(rsa_key):
    provider = make_keycloak_provider(rsa_key)
    access = await provider.verify_token(make_token(rsa_key))
    assert access is not None


async def test_expired_token_is_rejected(rsa_key):
    provider = make_keycloak_provider(rsa_key)
    assert await provider.verify_token(make_token(rsa_key, expires_in=-60)) is None


async def test_token_for_other_audience_is_rejected(rsa_key):
    provider = make_keycloak_provider(rsa_key)
    token = make_token(rsa_key, audience="some-other-service")
    assert await provider.verify_token(token) is None


async def test_badly_signed_token_is_rejected(rsa_key):
    other_key = JsonWebKey.generate_key("RSA", 2048, is_private=True)
    provider = make_keycloak_provider(rsa_key)
    assert await provider.verify_token(make_token(other_key)) is None


async def test_both_mode_accepts_api_key_and_token(rsa_key):
    verifier = JWTVerifier(
        public_key=rsa_key.as_pem(is_private=False).decode(),
        issuer=REALM_URL,
        audience="hugo-mcp",
        algorithm="RS256",
    )
    provider = ApiKeyOrKeycloakProvider(
        api_key=API_KEY,
        realm_url=REALM_URL,
        public_url="https://mcp.example.com",
        audience="hugo-mcp",
        resource_name="hugo",
        endpoints=ENDPOINTS,
        token_verifier=verifier,
    )
    assert await provider.verify_token(API_KEY) is not None
    assert await provider.verify_token(make_token(rsa_key)) is not None
    assert await provider.verify_token("nonsense") is None


# ── Keycloak mode (HTTP discovery surface) ────────────────────────────────────


async def test_keycloak_mode_serves_metadata_and_www_authenticate(monkeypatch):
    monkeypatch.setattr(
        verification_module,
        "discover_oidc_endpoints",
        lambda realm_url, *, issuer_override=None, timeout=None: ENDPOINTS,
    )
    config = make_config(
        MCP_AUTH_MODE="keycloak",
        KEYCLOAK_URL="http://keycloak.local",
        KEYCLOAK_REALM="hugo",
        KEYCLOAK_CLIENT_ID="hugo-mcp",
        MCP_PUBLIC_URL="https://mcp.example.com",
    )
    app = create_http_app(config)
    async with make_client(app) as client:
        metadata = await client.get("/.well-known/oauth-protected-resource")
        assert metadata.status_code == 200
        body = metadata.json()
        assert body["authorization_servers"] == [REALM_URL]
        assert body["scopes_supported"] == MCP_SCOPES
        assert body["token_endpoint"] == ENDPOINTS["token_endpoint"]
        assert body["authorization_endpoint"] == ENDPOINTS["authorization_endpoint"]

        # Path-scoped variant referenced by 401 responses (RFC 9728 §3.1)
        scoped = await client.get("/.well-known/oauth-protected-resource/mcp")
        assert scoped.status_code == 200

        response = await client.post("/mcp", json=INITIALIZE, headers=MCP_HEADERS)
        assert response.status_code == 401
        assert "resource_metadata" in response.headers["www-authenticate"]


# ── Keycloak mode (DCR /register proxy) ───────────────────────────────────────


def _keycloak_app(monkeypatch):
    """Build a Keycloak-mode HTTP app with discovery stubbed to ENDPOINTS."""
    monkeypatch.setattr(
        verification_module,
        "discover_oidc_endpoints",
        lambda realm_url, *, issuer_override=None, timeout=None: ENDPOINTS,
    )
    config = make_config(
        MCP_AUTH_MODE="keycloak",
        KEYCLOAK_URL="http://keycloak.local",
        KEYCLOAK_REALM="hugo",
        KEYCLOAK_CLIENT_ID="hugo-mcp",
        MCP_PUBLIC_URL="https://mcp.example.com",
    )
    return create_http_app(config)


class _FakeUpstream:
    """Canned httpx.Response stand-in returned by the fake AsyncClient."""

    def __init__(self, status_code: int, payload, *, text: str | None = None):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else ""

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                "upstream error", request=None, response=None
            )

    def json(self):
        if self._payload is _INVALID_JSON:
            raise ValueError("no JSON")
        return self._payload


_INVALID_JSON = object()


def _fake_async_client(monkeypatch, *, upstream=None, raise_exc=None):
    """Patch httpx.AsyncClient; capture the forwarded request for assertions.

    Only the outbound client the proxies open (``httpx.AsyncClient()`` with no
    transport) is faked; both .post (DCR) and .get (AS metadata) return the same
    canned upstream. The test's own ASGI client passes ``transport=`` and is
    delegated to the real class, so patching the shared module is harmless.
    """
    captured: dict = {}
    real_async_client = verification_module.httpx.AsyncClient

    class _FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, *, content, headers):
            captured["url"] = url
            captured["content"] = content
            captured["headers"] = headers
            if raise_exc is not None:
                raise raise_exc
            return upstream

        async def get(self, url):
            captured["url"] = url
            if raise_exc is not None:
                raise raise_exc
            return upstream

    def factory(*args, **kwargs):
        # The proxies build one shared client (timeout set at construction); the
        # test's ASGI client passes transport= and gets the real class.
        if "transport" in kwargs:
            return real_async_client(*args, **kwargs)
        return _FakeAsyncClient()

    monkeypatch.setattr(verification_module.httpx, "AsyncClient", factory)
    return captured


async def test_register_forwards_to_keycloak_and_relays_response(monkeypatch):
    captured = _fake_async_client(
        monkeypatch,
        upstream=_FakeUpstream(201, {"client_id": "generated-id"}),
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.post(
            "/register",
            json={"client_name": "Open WebUI", "redirect_uris": ["http://x/cb"]},
        )
    # Keycloak's status and body are relayed verbatim.
    assert response.status_code == 201
    assert response.json() == {"client_id": "generated-id"}
    # The request was forwarded to the realm's DCR endpoint with the body intact.
    assert captured["url"] == ENDPOINTS["registration_endpoint"]
    assert b"Open WebUI" in captured["content"]


async def test_register_relays_keycloak_rejection_status(monkeypatch):
    # When Keycloak's client-registration policy rejects DCR (e.g. 403), that
    # status must reach the client rather than being masked as a 200/500.
    _fake_async_client(
        monkeypatch,
        upstream=_FakeUpstream(403, {"error": "access_denied"}),
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.post("/register", json={"client_name": "x"})
    assert response.status_code == 403
    assert response.json()["error"] == "access_denied"


async def test_register_returns_502_on_upstream_transport_error(monkeypatch, caplog):
    caplog.set_level(logging.WARNING)
    _fake_async_client(
        monkeypatch, raise_exc=httpx.ConnectError("no route to host")
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.post("/register", json={"client_name": "x"})
    assert response.status_code == 502
    assert response.json()["error"] == "registration_proxy_error"
    assert "DCR proxy" in caplog.text


async def test_register_is_exempt_from_auth_gate(monkeypatch):
    # /register must not require an MCP credential (the caller has none yet) and
    # must not feed the rate limiter — a credential-less POST reaches the proxy.
    _fake_async_client(
        monkeypatch, upstream=_FakeUpstream(201, {"client_id": "id"})
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.post("/register", json={"client_name": "x"})
    assert response.status_code != 401


# ── Keycloak mode (AS-metadata proxy) ─────────────────────────────────────────


async def test_as_metadata_rewrites_registration_endpoint(monkeypatch):
    # Keycloak's real registration_endpoint is replaced with this server's
    # /register (rooted at MCP_PUBLIC_URL), so a client reading AS metadata from
    # the resource origin is pointed at a DCR endpoint it can reach.
    keycloak_doc = {
        "issuer": REALM_URL,
        "authorization_endpoint": ENDPOINTS["authorization_endpoint"],
        "token_endpoint": ENDPOINTS["token_endpoint"],
        "registration_endpoint": ENDPOINTS["registration_endpoint"],
        "jwks_uri": ENDPOINTS["jwks_uri"],
    }
    captured = _fake_async_client(
        monkeypatch, upstream=_FakeUpstream(200, keycloak_doc)
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.get("/.well-known/oauth-authorization-server")
    assert response.status_code == 200
    body = response.json()
    assert body["registration_endpoint"] == "https://mcp.example.com/register"
    # Other members are relayed unchanged from Keycloak's document.
    assert body["token_endpoint"] == ENDPOINTS["token_endpoint"]
    assert body["issuer"] == REALM_URL
    # The upstream fetched is the realm's own AS metadata.
    assert captured["url"] == (
        f"{REALM_URL}/.well-known/oauth-authorization-server"
    )


async def test_as_metadata_returns_502_on_upstream_failure(monkeypatch, caplog):
    caplog.set_level(logging.WARNING)
    _fake_async_client(
        monkeypatch, raise_exc=httpx.ConnectError("no route to host")
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.get("/.well-known/oauth-authorization-server")
    assert response.status_code == 502
    assert response.json()["error"] == "proxy_error"
    assert "AS-metadata proxy" in caplog.text


async def test_as_metadata_is_exempt_from_auth_gate(monkeypatch):
    # Served under /.well-known/*, so it is reachable without an MCP credential.
    _fake_async_client(
        monkeypatch, upstream=_FakeUpstream(200, {"issuer": REALM_URL})
    )
    app = _keycloak_app(monkeypatch)
    async with make_client(app) as client:
        response = await client.get("/.well-known/oauth-authorization-server")
    assert response.status_code != 401


class _FakeResponse:
    """Minimal stand-in for httpx.Response in OIDC discovery tests."""

    def __init__(self, document: dict):
        self._document = document

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self._document


def test_discovery_falls_back_when_keycloak_unreachable(monkeypatch, caplog):
    caplog.set_level(logging.WARNING)

    def unreachable(*args, **kwargs):
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(verification_module.httpx, "get", unreachable)
    # Endpoint paths still fall back to Keycloak conventions, but the issuer is
    # never guessed from the fetch URL — it must come from KEYCLOAK_ISSUER.
    issuer = "https://id.example.com/realms/hugo"
    endpoints = discover_oidc_endpoints(REALM_URL, issuer_override=issuer)
    assert endpoints["jwks_uri"] == ENDPOINTS["jwks_uri"]
    assert endpoints["token_endpoint"] == ENDPOINTS["token_endpoint"]
    assert endpoints["registration_endpoint"] == ENDPOINTS["registration_endpoint"]
    assert endpoints["issuer"] == issuer
    assert "OIDC discovery" in caplog.text


def test_discovery_failure_without_issuer_override_raises(monkeypatch):
    def unreachable(*args, **kwargs):
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(verification_module.httpx, "get", unreachable)
    # Without KEYCLOAK_ISSUER we refuse to substitute a realm_url-derived issuer,
    # which would reject every valid token whenever frontendUrl != KEYCLOAK_URL.
    with pytest.raises(RuntimeError, match="KEYCLOAK_ISSUER"):
        discover_oidc_endpoints(REALM_URL)


def test_discovery_issuer_override_wins_over_discovered(monkeypatch):
    discovered = dict(ENDPOINTS, issuer="http://keycloak.local/realms/hugo")
    monkeypatch.setattr(
        verification_module.httpx,
        "get",
        lambda *a, **k: _FakeResponse(discovered),
    )
    issuer = "https://id.example.com/realms/hugo"
    endpoints = discover_oidc_endpoints(REALM_URL, issuer_override=issuer)
    assert endpoints["issuer"] == issuer


def test_discovery_uses_discovered_issuer_when_no_override(monkeypatch):
    discovered = dict(ENDPOINTS, issuer="https://id.example.com/realms/hugo")
    monkeypatch.setattr(
        verification_module.httpx,
        "get",
        lambda *a, **k: _FakeResponse(discovered),
    )
    endpoints = discover_oidc_endpoints(REALM_URL)
    assert endpoints["issuer"] == "https://id.example.com/realms/hugo"


# ── Transport security ────────────────────────────────────────────────────────


def test_https_public_url_passes():
    check_transport_security(make_config(MCP_PUBLIC_URL="https://mcp.example.com"))


def test_http_localhost_warns(caplog):
    caplog.set_level(logging.WARNING)
    check_transport_security(make_config(MCP_PUBLIC_URL="http://localhost:8090"))
    assert "unencrypted" in caplog.text


def test_http_non_localhost_refuses_to_start():
    with pytest.raises(SystemExit, match="TLS"):
        check_transport_security(
            make_config(MCP_PUBLIC_URL="http://mcp.example.com:8090")
        )
