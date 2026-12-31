"""HTTP middleware for request correlation and structured access logging."""

import time
import uuid

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from modelbench.core.client_ip import resolve_client_ip

logger = structlog.get_logger(__name__)

_REQUEST_ID_HEADER = "X-Request-ID"
_MAX_REQUEST_ID_LENGTH = 128


def _is_valid_request_id(value: str) -> bool:
    return 1 <= len(value) <= _MAX_REQUEST_ID_LENGTH and all(
        33 <= ord(character) <= 126 for character in value
    )


def _resolve_request_id(scope: Scope) -> str:
    supplied = Headers(scope=scope).get("x-request-id")
    if supplied is not None and _is_valid_request_id(supplied):
        return supplied
    return uuid.uuid4().hex


class RequestLoggingMiddleware:
    """Attach a request ID and emit one structured log record per HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _resolve_request_id(scope)
        method: str = scope["method"]
        path: str = scope["path"]
        started_at = time.perf_counter()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)[_REQUEST_ID_HEADER] = request_id
            await send(message)

        with structlog.contextvars.bound_contextvars(request_id=request_id):
            try:
                await self.app(scope, receive, send_with_request_id)
            finally:
                logger.info(
                    "request.completed",
                    method=method,
                    path=path,
                    status_code=status_code,
                    duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
                )


class SecurityHeadersMiddleware:
    """Attach baseline security headers to every HTTP response."""

    _HEADERS = (
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"strict-origin-when-cross-origin"),
        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
    )

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for key, value in self._HEADERS:
                    headers[key.decode("ascii")] = value.decode("ascii")
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RateLimitMiddleware:
    """In-memory per-client sliding-window rate limiter for production."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        limit_per_minute: int,
        proxy_shared_secret: str | None = None,
    ) -> None:
        self.app = app
        self.limit = limit_per_minute
        self.window_seconds = 60.0
        self.proxy_shared_secret = proxy_shared_secret
        self._hits: dict[str, list[float]] = {}

    def _client_key(self, scope: Scope) -> str:
        client = scope.get("client")
        peer_host = str(client[0]) if client and len(client) > 0 else None
        resolved = resolve_client_ip(
            Headers(scope=scope),
            peer_host,
            self.proxy_shared_secret,
        )
        return resolved or "unknown"

    def _allow(self, key: str, now: float) -> bool:
        cutoff = now - self.window_seconds
        timestamps = [stamp for stamp in self._hits.get(key, []) if stamp > cutoff]
        if len(timestamps) >= self.limit:
            self._hits[key] = timestamps
            return False
        timestamps.append(now)
        self._hits[key] = timestamps
        if len(self._hits) > 10000:
            stale = [
                client
                for client, stamps in self._hits.items()
                if not stamps or stamps[-1] <= cutoff
            ]
            for client in stale:
                self._hits.pop(client, None)
        return True

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self.limit <= 0:
            await self.app(scope, receive, send)
            return
        if scope.get("method") == "OPTIONS":
            await self.app(scope, receive, send)
            return
        key = self._client_key(scope)
        now = time.monotonic()
        if not self._allow(key, now):
            response = JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Too many requests. Please retry shortly.",
                        "details": None,
                    }
                },
                headers={"Retry-After": "60"},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
