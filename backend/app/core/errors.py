from datetime import datetime, timezone
from fastapi import HTTPException, status

class AuraException(HTTPException):
    def __init__(self, status_code: int, error_code: str, message: str, details: dict = None):
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code,
                "message": message,
                "details": self.details
            }
        )

class AuthenticationError(AuraException):
    def __init__(self, message: str = "Authentication credentials were invalid or expired.", details: dict = None):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHENTICATED",
            message=message,
            details=details or {}
        )

class ForbiddenError(AuraException):
    def __init__(self, message: str = "You do not have permission to perform this action.", details: dict = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
            message=message,
            details=details or {}
        )

class ServiceUnavailableError(AuraException):
    def __init__(self, message: str = "Required service or dependency is currently unavailable.", details: dict = None):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="SERVICE_UNAVAILABLE",
            message=message,
            details=details or {}
        )

class SessionNotFoundError(AuraException):
    def __init__(self, session_id: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="SESSION_NOT_FOUND",
            message=f"Session '{session_id}' was not found.",
            details={"session_id": session_id}
        )

class NotFoundException(AuraException):
    def __init__(self, message: str, details: dict = None):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            message=message,
            details=details or {}
        )

class ValidationException(AuraException):
    def __init__(self, message: str, details: dict = None):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message=message,
            details=details or {}
        )

class ConflictException(AuraException):
    def __init__(self, message: str, details: dict = None):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
            message=message,
            details=details or {}
        )
