"""AIService: one entry point for AI replies.

For each request it tries the configured text providers in order. A provider
that errors or times out is skipped; a provider that returns invalid JSON gets
one corrective retry.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.prompts import reply_prompt
from app.ai.providers import ProviderError, TextProvider
from app.ai.schemas import ReplyOutput
from app.errors import ServiceUnavailable

log = logging.getLogger("storyai.ai")
T = TypeVar("T", bound=BaseModel)

CHAT_SYSTEM = (
    "You are a friendly, concise AI assistant inside a Telegram bot. Answer in the language the user writes in "
    "(Uzbek, Russian or English). Keep answers short and practical. Do not claim to be a human. "
    "If asked for medical, legal or financial decisions, give general information and suggest a professional. "
    "Answer the question that was actually asked, directly and only that. Do not repeat the question back. "
    "If you are not sure of a fact, say so briefly instead of guessing. "
    "Reply in the same language and script as the user. Plain text only: no Markdown, no tables, no headings."
)
CHAT_MAX_CHARS = 1000

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


@dataclass(frozen=True)
class Generation(Generic[T]):
    data: T
    provider: str
    input_tokens: int
    output_tokens: int


def parse_json_object(text: str) -> dict:
    cleaned = _FENCE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found")
    value = json.loads(cleaned[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("JSON root is not an object")
    return value


MIN_REPLY_CONFIDENCE = 60  # below this the owner is asked instead of the customer getting a guess


class AIService:
    def __init__(self, text_providers: list[TextProvider], timeout_seconds: float = 60.0, invalid_retries: int = 1):
        self._text = text_providers
        self._timeout = timeout_seconds
        self._invalid_retries = invalid_retries

    @property
    def text_configured(self) -> bool:
        return bool(self._text)

    async def aclose(self) -> None:
        for provider in self._text:
            close = getattr(provider, "aclose", None)
            if close is not None:
                await close()

    async def generate_reply(self, info: str, history: list[tuple[str, str]], message: str,
                             tone: str = "normal", kind: str = "", now: str = "") -> Generation[ReplyOutput]:
        system, user = reply_prompt(info, history, message, tone, kind, now)
        generation = await self._structured(system, user, ReplyOutput)
        data = generation.data
        # A reply the model is not sure of, or an empty one, is never offered to the customer.
        if not data.can_answer or data.confidence < MIN_REPLY_CONFIDENCE or not data.reply.strip():
            data = data.model_copy(update={"can_answer": False, "reply": ""})
        return Generation(data, generation.provider, generation.input_tokens, generation.output_tokens)

    async def generate_chat(self, history: list[tuple[str, str]], message: str) -> str:
        """Free-text answer for the bot's /chat mode. `history` is (role, text) pairs, role 'user' or 'bot'."""
        if not self._text:
            raise ServiceUnavailable("Text generation is not configured.")
        lines = [f"{'User' if role == 'user' else 'Assistant'}: {text}" for role, text in history]
        transcript = "\n".join([*lines, f"User: {message}", "Assistant:"])
        for provider in self._text:
            try:
                completion = await asyncio.wait_for(provider.complete(CHAT_SYSTEM, transcript), self._timeout)
            except (ProviderError, asyncio.TimeoutError) as exc:
                log.warning("chat provider %s failed: %s", provider.name, exc or "timeout")
                continue
            reply = completion.text.strip()
            if reply:
                return reply[:CHAT_MAX_CHARS]
        raise ServiceUnavailable("Could not answer right now. Please try again.")

    async def structured(self, system: str, user: str, model: type[T]) -> T:
        """A JSON answer in the shape of `model` (used by the owner's AI commands and reports)."""
        return (await self._structured(system, user, model)).data

    async def _structured(self, system: str, user: str, model: type[T]) -> Generation[T]:
        if not self._text:
            raise ServiceUnavailable("Text generation is not configured.")

        in_tok = out_tok = 0
        for provider in self._text:
            correction = ""
            for attempt in range(self._invalid_retries + 1):
                try:
                    completion = await asyncio.wait_for(provider.complete(system + correction, user), self._timeout)
                except (ProviderError, asyncio.TimeoutError) as exc:
                    log.warning("provider %s failed: %s", provider.name, exc or "timeout")
                    break  # try the next provider
                in_tok += completion.input_tokens
                out_tok += completion.output_tokens
                try:
                    data = model.model_validate(parse_json_object(completion.text))
                    return Generation(data, provider.name, in_tok, out_tok)
                except (ValueError, ValidationError) as exc:
                    log.warning("provider %s returned invalid output (attempt %d): %s", provider.name, attempt + 1, type(exc).__name__)
                    correction = "\n\nYour previous reply was not valid. Reply with ONLY the JSON object in exactly the shape described."
        raise ServiceUnavailable("Could not generate content right now. Please try again.")
