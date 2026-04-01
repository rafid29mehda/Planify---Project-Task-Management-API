import uuid
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError


class TaskFlowException(Exception):
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "internal_error"
    message: str = "An unexpected error occurred"

    def __init__(self, message: str | None = None):
        if message:
            self.message = message
        super().__init__(self.message)


class NotFoundError(TaskFlowException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"
    message = "Resource not found"


class ForbiddenError(TaskFlowException):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "forbidden"
    message = "You do not have permission to perform this action"


class UnauthorizedError(TaskFlowException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "unauthorized"
    message = "Authentication required"


class ConflictError(TaskFlowException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "conflict"
    message = "Resource already exists"


class BadRequestError(TaskFlowException):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "bad_request"
    message = "Invalid request"


def _error_response(
    request: Request, status_code: int, error_code: str, message: str
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=status_code,
        content={
            "error": error_code,
            "message": message,
            "request_id": str(request_id),
        },
    )


async def taskflow_exception_handler(request: Request, exc: TaskFlowException) -> JSONResponse:
    return _error_response(request, exc.status_code, exc.error_code, exc.message)


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    message = "; ".join(
        f"{' -> '.join(str(loc) for loc in e['loc'])}: {e['msg']}" for e in errors
    )
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, "validation_error", message)


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return _error_response(
        request,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "internal_error",
        "An unexpected error occurred",
    )
