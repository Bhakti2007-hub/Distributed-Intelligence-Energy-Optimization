"""Domain exceptions and HTTP error helpers for ORBIT."""

from __future__ import annotations


class OrbitError(Exception):
    """Base domain exception."""

    def __init__(self, message: str, status_code: int = 400, code: str = "orbit_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class NotFoundError(OrbitError):
    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            message=f"{resource} '{identifier}' was not found.",
            status_code=404,
            code="not_found",
        )


class ConflictError(OrbitError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=409, code="conflict")


class ValidationDomainError(OrbitError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=422, code="validation_error")


class ModelNotReadyError(OrbitError):
    def __init__(self, message: str = "ML scheduler model is not trained yet.") -> None:
        super().__init__(message=message, status_code=409, code="model_not_ready")


class NoEligibleNodeError(OrbitError):
    def __init__(self, message: str = "No enabled node satisfies workload capacity constraints.") -> None:
        super().__init__(message=message, status_code=422, code="no_eligible_node")
