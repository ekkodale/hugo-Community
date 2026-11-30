"""Failed-attempt rate limiting and the ASGI auth gate for the Hugo MCP Server.

On top of FastMCP's token verification (which returns HTTP 401 with a
WWW-Authenticate header), AuthGateMiddleware adds failed-attempt logging and
rate limiting, rewrites the X-API-Key header, and gates rate-limited clients
with HTTP 429. /health, /.well-known/*, and /register bypass the gate; /register
additionally has its own per-IP request-rate limit. State is per-process and
in-memory.
"""

import base64
import binascii
import ipaddress
import json
import logging
import time
from collections import defaultdict, deque

from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# Rate limit for failed authentication attempts, per client IP.
MAX_AUTH_FAILURES = 10
FAILURE_WINDOW_SECONDS = 60
BLOCK_SECONDS = 300

# Upper bound on a bearer token we bother to decode when classifying a 401 (see
# _is_expired_jwt). Well beyond a real JWT (a few KB), small enough that the
# decode can't be used to amplify load.
_MAX_JWT_BYTES = 8192


def _is_expired_jwt(
    token: str,
    *,
    expected_issuer: str | None = None,
    expected_audience: str | None = None,
) -> bool:
    """Best-effort check whether a bearer token is a JWT issued for this resource
    whose only defect is an expired `exp`.

    Reads the claims without verifying the signature — purely to classify a 401
    as "expired token, likely mid-refresh" rather than "bad credential", so the
    rate limiter can spare it (see AuthGateMiddleware). Not an auth decision: a
    forged expired JWT still fails signature verification and is rejected; it
    simply isn't counted, which costs nothing since brute force targets the
    signature and those tokens are not expired.

    Matching `iss`/`aud` (when provided) keeps the exemption to tokens that look
    minted for us, so a foreign or nonsense token still counts. `aud` may be a
    string or a list per RFC 7519. Any parse failure returns False.
    """
    # Runs on every credentialed 401 — the very path an attacker floods. Cap the
    # length before decoding so an oversized value can't amplify into a large
    # base64 decode; real access tokens are a few KB. Over the cap it isn't a
    # legitimate token, so it counts (return False) rather than being exempted.
    if len(token) > _MAX_JWT_BYTES:
        return False
    parts = token.split(".")
    if len(parts) != 3:
        return False
    try:
        # JWT segments are base64url without padding; add the max padding
        # (urlsafe_b64decode ignores the excess).
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=="))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return False
    exp = payload.get("exp")
    # bool is an int subclass; exclude it so `"exp": true` isn't read as a time.
    if isinstance(exp, bool) or not isinstance(exp, (int, float)):
        return False
    if exp >= time.time():
        return False
    if expected_issuer is not None and payload.get("iss") != expected_issuer:
        return False
    if expected_audience is not None:
        aud = payload.get("aud")
        allowed = aud if isinstance(aud, list) else [aud]
        if expected_audience not in allowed:
            return False
    return True


class RateLimiter:
    """Blocks clients after repeated authentication failures.

    After `max_failures` failures within `window_seconds`, the client IP is
    blocked for `block_seconds` and receives HTTP 429 until the block expires.
    State is in-memory and per-process.
    """

    def __init__(
        self,
        max_failures: int = MAX_AUTH_FAILURES,
        window_seconds: float = FAILURE_WINDOW_SECONDS,
        block_seconds: float = BLOCK_SECONDS,
    ):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.block_seconds = block_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._blocked_until: dict[str, float] = {}

    def record_failure(self, client: str) -> None:
        now = time.monotonic()
        failures = self._failures[client]
        failures.append(now)
        while failures and failures[0] <= now - self.window_seconds:
            failures.popleft()
        if len(failures) >= self.max_failures:
            self._blocked_until[client] = now + self.block_seconds
            # Drop the bucket so many distinct IPs don't leak empty deques.
            del self._failures[client]
            logger.warning(
                f"Rate limit engaged: blocking client {client} for "
                f"{self.block_seconds:.0f}s after {self.max_failures} failed "
                "authentication attempts"
            )

    def retry_after(self, client: str) -> int | None:
        """Seconds until the client is unblocked, or None if not blocked."""
        blocked_until = self._blocked_until.get(client)
        if blocked_until is None:
            return None
        remaining = blocked_until - time.monotonic()
        if remaining <= 0:
            del self._blocked_until[client]
            return None
        return max(1, int(remaining))


class RequestRateLimiter:
    """Per-IP sliding-window cap on request rate for a single endpoint.

    Unlike RateLimiter (which counts auth *failures* and blocks a client for a
    fixed cooldown), this counts *every* request in the window and rejects once
    the cap is exceeded — the client resumes as soon as older requests age out.
    Used to bound registration-flood DoS on the unauthenticated /register
    endpoint. State is in-memory and per-process.
    """

    def __init__(self, max_requests: int, window_seconds: float):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client: str) -> int | None:
        """Record a request; return None if allowed, else seconds until a slot frees."""
        now = time.monotonic()
        requests = self._requests[client]
        while requests and requests[0] <= now - self.window_seconds:
            requests.popleft()
        if len(requests) >= self.max_requests:
            # Oldest timestamp leaves the window first; that is when a slot frees.
            retry_after = self.window_seconds - (now - requests[0])
            return max(1, int(retry_after))
        requests.append(now)
        return None


class AuthGateMiddleware:
    """ASGI middleware wrapped around the MCP HTTP app.

    - rejects rate-limited clients with HTTP 429 before they reach the endpoint,
    - accepts the API key via the 'X-API-Key' header by rewriting it to the
      'Authorization' header FastMCP's auth layer reads (apikey/both modes),
    - logs every failed authentication attempt — never the credential itself —
      and feeds the rate limiter, except expired JWTs (a client mid-refresh).

    /health, /.well-known/*, and /register bypass the auth gate. /register is
    additionally subject to its own request-rate limit (see register_limiter).
    Rate-limit state is per-process and in-memory; the client is keyed by IP
    (see _client_ip and MCP_TRUST_PROXY_HEADERS for behaviour behind a proxy).
    """

    # Endpoints reachable without an MCP credential. Matched exactly (or with a
    # trailing slash) rather than by prefix, so a future route like /registeree
    # or /healthz doesn't inherit the exemption. /.well-known/ is the exception:
    # it has legitimate subpaths (e.g. the path-scoped resource metadata), so it
    # stays a prefix match.
    #
    # /register is the RFC 7591 DCR proxy (KeycloakProvider._register_endpoint):
    # the caller has no MCP credential yet, so it must not hit the auth gate or
    # feed the failed-attempt rate limiter. Keycloak enforces its own policy.
    EXEMPT_EXACT = ("/health", "/register")
    EXEMPT_PREFIXES = ("/.well-known/",)
    REGISTER_PATH = "/register"

    def __init__(
        self,
        app,
        *,
        accept_api_key_header: bool,
        trust_proxy_headers: bool = False,
        rate_limiter: RateLimiter | None = None,
        register_limiter: RequestRateLimiter | None = None,
        expected_issuer: str | None = None,
        expected_audience: str | None = None,
    ):
        self.app = app
        self.accept_api_key_header = accept_api_key_header
        self.trust_proxy_headers = trust_proxy_headers
        self.rate_limiter = rate_limiter or RateLimiter()
        self.register_limiter = register_limiter
        # Used to keep the expired-token exemption to JWTs minted for this
        # resource; None in apikey mode, where credentials are not JWTs.
        self.expected_issuer = expected_issuer
        self.expected_audience = expected_audience

    def _is_exempt(self, path: str) -> bool:
        """Whether `path` bypasses the auth gate.

        Exact endpoints match the path exactly or with a trailing-slash subpath
        (`/register` and `/register/`, but not `/registeree`); /.well-known/
        stays a prefix match because it has legitimate subpaths.
        """
        if any(path == p or path.startswith(f"{p}/") for p in self.EXEMPT_EXACT):
            return True
        return path.startswith(self.EXEMPT_PREFIXES)

    async def _too_many_requests(
        self,
        retry_after: int,
        scope,
        receive,
        send,
        *,
        detail: str = "Too many requests. Try again later.",
    ) -> None:
        """Send an HTTP 429 with a Retry-After header."""
        response = JSONResponse(
            {"error": "too_many_requests", "error_description": detail},
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )
        await response(scope, receive, send)

    def _client_ip(self, scope) -> str:
        """Identify the client for rate limiting.

        Defaults to the socket peer. When proxy headers are trusted, use the
        *right-most* X-Forwarded-For entry — the one the trusted proxy appended,
        which a client cannot forge. The left-most entries are client-supplied:
        keying on them would let an attacker mint a fresh bucket per request and
        never trip the limit. A non-IP value falls back to the socket peer.
        """
        if self.trust_proxy_headers:
            for key, value in scope["headers"]:
                if key == b"x-forwarded-for":
                    candidate = value.decode("latin-1").split(",")[-1].strip()
                    try:
                        return str(ipaddress.ip_address(candidate))
                    except ValueError:
                        break  # malformed — fall back to the socket peer
        client = scope.get("client")
        return client[0] if client else "unknown"

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope["path"]
        if self._is_exempt(path):
            # /register is unauthenticated (RFC 7591 bootstrap) but not
            # unlimited: cap the request rate per IP so a registration flood
            # can't exhaust Keycloak's client quota and lock out legitimate
            # clients (DoS on the OAuth handshake).
            if self.register_limiter is not None and (
                path == self.REGISTER_PATH
                or path.startswith(f"{self.REGISTER_PATH}/")
            ):
                register_retry = self.register_limiter.check(self._client_ip(scope))
                if register_retry is not None:
                    await self._too_many_requests(register_retry, scope, receive, send)
                    return
            await self.app(scope, receive, send)
            return

        client_ip = self._client_ip(scope)

        retry_after = self.rate_limiter.retry_after(client_ip)
        if retry_after is not None:
            await self._too_many_requests(
                retry_after,
                scope,
                receive,
                send,
                detail="Too many failed authentication attempts. Try again later.",
            )
            return

        headers: list[tuple[bytes, bytes]] = scope["headers"]
        bearer = next(
            (v for k, v in headers if k == b"authorization"), None
        )
        if self.accept_api_key_header and bearer is None:
            api_key = next((v for k, v in headers if k == b"x-api-key"), None)
            if api_key is not None:
                bearer = b"Bearer " + api_key
                scope = {
                    **scope,
                    "headers": [*headers, (b"authorization", bearer)],
                }
        has_credentials = bearer is not None

        response_status: dict[str, int] = {}

        async def send_wrapper(message) -> None:
            if message["type"] == "http.response.start":
                response_status["status"] = message["status"]
            await send(message)

        await self.app(scope, receive, send_wrapper)

        if response_status.get("status") == 401:
            # An expired-but-well-formed JWT is a legitimate client mid-refresh,
            # not an attack — retries with such a token must not trip the limiter.
            expired = has_credentials and _is_expired_jwt(
                bearer.decode("latin-1").removeprefix("Bearer ").strip(),
                expected_issuer=self.expected_issuer,
                expected_audience=self.expected_audience,
            )
            if not has_credentials:
                reason = "missing credentials"
            elif expired:
                reason = "expired token"
            else:
                reason = "invalid credentials"
            logger.warning(f"Authentication failed for {client_ip} on {path} ({reason})")
            # Count only attempts that carried a non-expired credential. A
            # credential-less 401 is the normal first step of OAuth discovery,
            # and an expired token is a client awaiting refresh; counting either
            # would lock out conformant clients. Brute force carries a live
            # credential and is still caught.
            if has_credentials and not expired:
                self.rate_limiter.record_failure(client_ip)
