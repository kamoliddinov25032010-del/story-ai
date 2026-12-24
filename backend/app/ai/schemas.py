"""The model's reply to a customer message: validated before anything reaches a customer."""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, StringConstraints


def _clean(value):
    if not isinstance(value, str):
        return value
    return "".join(ch for ch in value if ch == "\n" or ord(ch) >= 32).strip()


class ReplyOutput(BaseModel):
    can_answer: bool
    reply: Annotated[str, BeforeValidator(_clean), StringConstraints(max_length=1500)] = ""
