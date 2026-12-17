class AppError(Exception):
    """Base class for errors the API turns into explicit HTTP responses."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class SensitiveDataConfirmationError(ConflictError):
    code = "sensitive_data_confirmation_required"


class DraftUnavailableError(AppError):
    """The LLM could not draft a process; the client falls back to the manual form (RS-98)."""

    status_code = 503
    code = "draft_unavailable"


class LimitExceededError(AppError):
    status_code = 422
    code = "limit_exceeded"
