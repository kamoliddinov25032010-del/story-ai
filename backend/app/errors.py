"""Errors the bot can show to a user. Anything else is logged and answered with a generic message."""
from __future__ import annotations


class AppError(Exception):
    message = "Request could not be processed."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)
        if message:
            self.message = message


class QuotaExceeded(AppError):
    message = "You have reached the limit of your plan."


class ServiceUnavailable(AppError):
    message = "This feature is temporarily unavailable. Please try again later."
