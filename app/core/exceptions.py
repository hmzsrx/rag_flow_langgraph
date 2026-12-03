"""Domain exceptions.

Services and infrastructure raise these; the API layer translates them into
consistent HTTP error responses.
"""

from __future__ import annotations


class AppError(Exception):
    """Base class for expected application errors."""

    status_code: int = 500
    code: str = "internal_error"
    default_message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ConfigurationError(AppError):
    status_code = 500
    code = "configuration_error"
    default_message = "The application is not configured correctly."


class InvalidInputError(AppError):
    status_code = 422
    code = "invalid_input"
    default_message = "The request is invalid."


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    default_message = "The requested resource was not found."


class ThreadNotFoundError(NotFoundError):
    code = "thread_not_found"
    default_message = "Thread not found."


class UnsupportedDocumentError(AppError):
    status_code = 400
    code = "unsupported_document"
    default_message = "The uploaded document is not supported."


class DocumentTooLargeError(AppError):
    status_code = 413
    code = "document_too_large"
    default_message = "The document is too large."


class DocumentExtractionError(AppError):
    status_code = 422
    code = "document_extraction_failed"
    default_message = "Text could not be extracted from the document."


class ExternalServiceError(AppError):
    status_code = 502
    code = "external_service_error"
    default_message = "An external service is currently unavailable."


class AuthenticationError(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "A valid API token is required."
