"""Errors that are safe to show to users.

Anything that is not an AppError is logged server-side and returned to the
client as a generic message, so internals never leak.
"""
from __future__ import annotations


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    message = "Request could not be processed."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)
        if message:
            self.message = message


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"
    message = "Authentication required."


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    message = "You do not have access to this resource."


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    message = "Resource not found."


class QuotaExceeded(AppError):
    status_code = 429
    code = "quota_exceeded"
    message = "You have reached the limit of your plan."


class ServiceUnavailable(AppError):
    status_code = 503
    code = "service_unavailable"
    message = "This feature is temporarily unavailable. Please try again later."


class RateLimited(AppError):
    status_code = 429
    code = "rate_limited"
    message = "Too many requests. Please try again shortly."

    def __init__(self, retry_after: int = 1):
        super().__init__()
        self.retry_after = max(1, int(retry_after))
