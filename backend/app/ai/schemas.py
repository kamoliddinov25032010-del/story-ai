"""The model's reply to a customer message: validated before anything reaches a customer."""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, StringConstraints


def _clean(value):
    if not isinstance(value, str):
        return value
    return "".join(ch for ch in value if ch == "\n" or ord(ch) >= 32).strip()


class ReplyOutput(BaseModel):
    # Written first so the model reasons before it decides. Never shown to customers or stored.
    thought: Annotated[str, BeforeValidator(_clean), StringConstraints(max_length=800)] = ""
    can_answer: bool
    # How sure the model is that every fact in the reply is written in the owner's info.
    # A missing score counts as moderately sure, so older replies are not all blocked.
    confidence: int = Field(default=70, ge=0, le=100)
    reply: Annotated[str, BeforeValidator(_clean), StringConstraints(max_length=1500)] = ""
