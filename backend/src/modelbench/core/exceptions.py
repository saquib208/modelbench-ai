"""Application exceptions and global exception handlers."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import cast

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = structlog.get_logger(__name__)

_HTTP_ERROR_CODES: dict[int, str] = {
    HTTPStatus.BAD_REQUEST: "bad_request",
    HTTPStatus.UNAUTHORIZED: "unauthorized",
    HTTPStatus.FORBIDDEN: "forbidden",
    HTTPStatus.NOT_FOUND: "not_found",
    HTTPStatus.METHOD_NOT_ALLOWED: "method_not_allowed",
    HTTPStatus.CONFLICT: "conflict",
    HTTPStatus.UNPROCESSABLE_ENTITY: "unprocessable_entity",
    HTTPStatus.TOO_MANY_REQUESTS: "too_many_requests",
}


class AppError(Exception):
    """Base exception for expected application errors returned to API clients."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "application_error",
        status_code: int = 500,
        details: object | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details}},
        headers=dict(headers) if headers is not None else None,
    )


def _status_phrase(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Request failed."


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected failures and return a safe, generic error response."""

    logger.error(
        "unhandled_exception",
        method=request.method,
        path=request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return _error_response(
        status_code=500,
        code="internal_server_error",
        message="An unexpected error occurred.",
    )


async def app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Convert known application errors into the consistent error schema."""

    error = cast(AppError, exc)
    if error.status_code >= 500:
        logger.error(
            "application_error",
            code=error.code,
            status_code=error.status_code,
            exc_info=(type(error), error, error.__traceback__),
        )
    response = _error_response(
        status_code=error.status_code,
        code=error.code,
        message=error.message,
        details=error.details,
    )
    if getattr(request.state, "clear_session_cookie", False):
        settings = getattr(request.app.state, "settings", None)
        response.delete_cookie(
            key="mb_session",
            path="/",
            httponly=True,
            samesite="lax",
            secure=bool(getattr(settings, "cookie_secure", False)),
        )
    return response


async def http_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Convert FastAPI and Starlette HTTP exceptions into the error schema."""

    error = cast(StarletteHTTPException, exc)
    code = _HTTP_ERROR_CODES.get(error.status_code, "http_error")
    if isinstance(error.detail, str):
        message = error.detail
        details: object | None = None
    else:
        message = _status_phrase(error.status_code)
        details = error.detail
    return _error_response(
        status_code=error.status_code,
        code=code,
        message=message,
        details=details,
        headers=error.headers,
    )


async def validation_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Return validation errors without echoing raw input values."""

    error = cast(RequestValidationError, exc)
    details = [
        {
            "type": issue["type"],
            "loc": list(issue["loc"]),
            "msg": issue["msg"],
        }
        for issue in error.errors()
    ]
    return _error_response(
        status_code=422,
        code="validation_error",
        message="Request validation failed.",
        details=details,
    )
