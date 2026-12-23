"""Central application exception hierarchy and FastAPI exception handlers."""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base domain/application error translated cleanly to HTTP or MCP errors."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class AuthenticationError(AppError):
    def __init__(self, message: str = "Invalid or missing authentication credentials.") -> None:
        super().__init__(
            "AUTHENTICATION_ERROR", message, status_code=status.HTTP_401_UNAUTHORIZED
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to access this resource.") -> None:
        super().__init__(
            "FORBIDDEN", message, status_code=status.HTTP_403_FORBIDDEN
        )


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: str = "") -> None:
        msg = f"{resource} not found." if not identifier else f"{resource} '{identifier}' not found."
        super().__init__(
            "NOT_FOUND",
            msg,
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "id": identifier},
        )


class ConflictError(AppError):
    def __init__(
        self, code: str, message: str, *, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(
            code, message, status_code=status.HTTP_409_CONFLICT, details=details
        )


class GuardrailViolationError(AppError):
    """Raised when a hard safety, diet, allergen, budget, open-hours, or order rule fails."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = status.HTTP_422_UNPROCESSABLE_CONTENT,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=status_code, details=details)


class RateLimitError(AppError):
    def __init__(self, message: str = "Rate limit exceeded. Please try again shortly.") -> None:
        super().__init__(
            "RATE_LIMITED",
            message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized JSON error handlers to the FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Invalid request payload or parameters.",
                    "details": {"issues": exc.errors()},
                }
            },
        )
