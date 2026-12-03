"""Domain exceptions and safe FastAPI error handlers for the Policies module."""

import logging
import uuid
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from modules.Policies.schemas.create_policy_category_schema import (
    ErrorBody,
    ErrorResponseEnvelope,
)

logger = logging.getLogger(__name__)


class PoliciesBaseException(Exception):
    """Base exception for Policies API contract errors."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


class MalformedRequestException(PoliciesBaseException):
    """Raised when the HTTP request payload is malformed (400)."""

    def __init__(self, message: str = "Malformed request") -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BAD_REQUEST",
            message=message,
        )


class UnauthenticatedException(PoliciesBaseException):
    """Raised when authentication credentials are missing or invalid (401)."""

    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message=message,
        )


class ForbiddenAccessException(PoliciesBaseException):
    """Raised when an authenticated caller lacks permission (403)."""

    def __init__(self, message: str = "Access denied") -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message=message,
        )


class PolicyCategoryConflictException(PoliciesBaseException):
    """Raised on duplicate category name or idempotency conflict (409)."""

    def __init__(self, message: str = "Category already exists") -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            message=message,
        )


class UnsupportedMediaTypeException(PoliciesBaseException):
    """Raised when Content-Type is not application/json (415)."""

    def __init__(self, message: str = "Content-Type must be application/json") -> None:
        super().__init__(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code="UNSUPPORTED_MEDIA_TYPE",
            message=message,
        )


class RequestValidationException(PoliciesBaseException):
    """Raised when request validation fails (422)."""

    def __init__(
        self,
        message: str = "Validation error",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=message,
            details=details,
        )


class DependencyUnavailableException(PoliciesBaseException):
    """Raised when a required runtime dependency is disabled or unavailable (503)."""

    def __init__(self, message: str = "Required dependency unavailable") -> None:
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="SERVICE_UNAVAILABLE",
            message=message,
        )


def resolve_request_id(request: Request) -> str:
    """Reuse an existing request state ID, safe X-Request-Id header, or generate UUID4."""
    existing = getattr(request.state, "request_id", None)
    if isinstance(existing, str) and existing:
        return existing

    header_value = request.headers.get("X-Request-Id", "").strip()
    if header_value and len(header_value) <= 128 and header_value.isprintable():
        request.state.request_id = header_value
        return header_value

    generated = str(uuid.uuid4())
    request.state.request_id = generated
    return generated


def build_error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    """Create a sanitized JSON error response with standard headers."""
    request_id = resolve_request_id(request)
    envelope = ErrorResponseEnvelope(
        error=ErrorBody(code=code, message=message, details=details or []),
        requestId=request_id,
    )
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
        headers={
            "X-Request-Id": request_id,
            "Cache-Control": "no-store",
        },
    )


def register_policies_exception_handlers(app: FastAPI) -> None:
    """Register Policies contract exception handlers on the FastAPI app."""

    @app.exception_handler(PoliciesBaseException)
    async def handle_policies_exception(
        request: Request, exc: PoliciesBaseException
    ) -> JSONResponse:
        return build_error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        if any(err.get("type") == "json_invalid" for err in errors):
            return build_error_response(
                request=request,
                status_code=status.HTTP_400_BAD_REQUEST,
                code="BAD_REQUEST",
                message="Malformed JSON request body",
            )

        sanitized_details = [
            {
                "field": ".".join(str(part) for part in err.get("loc", ())),
                "message": str(err.get("msg", "Invalid value")),
            }
            for err in errors
        ]
        return build_error_response(
            request=request,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Validation error",
            details=sanitized_details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            415: "UNSUPPORTED_MEDIA_TYPE",
            422: "VALIDATION_ERROR",
            503: "SERVICE_UNAVAILABLE",
        }
        return build_error_response(
            request=request,
            status_code=exc.status_code,
            code=code_map.get(exc.status_code, "HTTP_ERROR"),
            message=str(exc.detail) if exc.detail else "Request failed",
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = resolve_request_id(request)
        logger.exception("Unhandled error for requestId=%s", request_id, exc_info=exc)
        return build_error_response(
            request=request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="An internal server error occurred",
        )
