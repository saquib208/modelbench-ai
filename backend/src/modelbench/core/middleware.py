"""HTTP middleware for request correlation and structured access logging."""

import time
import uuid

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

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
